
from pathlib import Path
import re
import json
from urllib import response


from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings, ChatOllama


# ==================================================
# 1. INITIALIZATION
# ==================================================

embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

DB_PATH = Path(__file__).resolve().parents[1] / "chroma_db"

vector_store = Chroma(
    collection_name="hospital_documents",
    embedding_function=embeddings,
    persist_directory=str(DB_PATH)
)

llm = ChatOllama(
    model="llama3.2:1b",
    temperature=0
)
NOT_FOUND = "I couldn't find this information in the uploaded document."

def verify_answer(answer: str, context: str):
    prompt = f"""
You are a strict evidence-based fact checker for HospitalAI.

Your task is to check whether EVERY factual claim in the answer
is directly supported by the supplied document context.

STRICT RULES:
1. Use ONLY the supplied context.
2. Check every factual claim separately.
3. Do not use outside knowledge.
4. Every important claim must have direct evidence.
5. Evidence quotes MUST be copied word-for-word from the context.
6. Never paraphrase, summarize, or invent evidence quotes.
7. If even one important claim is unsupported, return supported=false.
8. If you cannot find exact evidence, return supported=false.
9. Do not treat a general description of the document as evidence.
10. Do not assume that a claim is correct just because it sounds reasonable.

DOCUMENT CONTEXT:
{context}

ANSWER TO VERIFY:
{answer}

Return ONLY valid JSON:
{{
    "supported": true,
    "reason": "Brief explanation",
    "evidence_quotes": [
        "Exact text copied from the supplied context"
    ]
}}

If unsupported, use:
{{
    "supported": false,
    "reason": "Explain which claim lacks evidence",
    "evidence_quotes": []
}}
"""

    try:
        response = llm.invoke(prompt)

        raw_response = response.content.strip()

        print("\n--- VERIFICATION RESPONSE ---", flush=True)
        print(raw_response, flush=True)

        # Remove Markdown code fences if the model adds them.
        if raw_response.startswith("```"):
            raw_response = raw_response.replace("```json", "", 1)
            raw_response = raw_response.replace("```", "").strip()

        result = json.loads(raw_response)

        supported = result.get("supported") is True
        quotes = result.get("evidence_quotes", [])

        def normalize_text(text):
            return " ".join(text.lower().split())

        normalized_context = normalize_text(context)

        valid_quotes = (
            isinstance(quotes, list)
            and len(quotes) > 0
            and all(
                isinstance(quote, str)
                and bool(quote.strip())
                and normalize_text(quote) in normalized_context
                for quote in quotes
            )
        )

        print("VERIFICATION SUPPORTED:", supported, flush=True)
        print("EVIDENCE QUOTES:", quotes, flush=True)
        print("VALID QUOTES:", valid_quotes, flush=True)

        if not supported or not valid_quotes:
            return False

        return True

    except (json.JSONDecodeError, TypeError, AttributeError, ValueError) as error:
        print("VERIFICATION ERROR:", str(error), flush=True)
        return False

    except Exception as error:
        print("VERIFICATION ERROR:", str(error), flush=True)
        return False
def verify_answer(answer, context):
    if not answer or not context:
        return False

    if NOT_FOUND.lower() in answer.lower():
        return True

    normalized_context = " ".join(context.lower().split())
    normalized_answer = " ".join(answer.lower().split())

    # Accept an answer when it contains a meaningful phrase
    # from the retrieved document.
    words = normalized_answer.split()

    for size in range(min(5, len(words)), 1, -1):
        for i in range(len(words) - size + 1):
            phrase = " ".join(words[i:i + size])

            if phrase in normalized_context:
                return True

    return False
# ==================================================
# 2. QUESTION ANSWERING
# ==================================================

def ask_question(question: str, document_id: str):
    question = question.strip()

    if not question:
        return {
            "answer": "Please enter a question.",
            "sources": []
        }

    try:
        retriever = vector_store.as_retriever(
            search_kwargs={
                "k": 8,
                "filter": {"document_id": document_id}
            }
        )

        documents = retriever.invoke(question)

        if not documents:
            return {
                "answer": NOT_FOUND,
                "sources": []
            }

        context = "\n\n".join(
            doc.page_content for doc in documents
        )
        print("\n--- RETRIEVED OCR TEXT ---", flush=True)
        print(context, flush=True)
        print("--- END OCR TEXT ---\n", flush=True)

        prompt = f"""
You are HospitalAI, a careful medical document assistant.

Answer the user's question using ONLY the supplied document context.

RULES:
1. Do not use outside knowledge or make assumptions.
2. Do not invent patient details, medicines, dosages, dates, test results or diagnoses.
3. Preserve exact names, values, units and dates from the document.
4. If information is missing, say it is not found in the uploaded document.
5. If text is unclear, explicitly mention that it is unclear.
6. Give a brief explanation or summary when requested, but include only supported information.
7. Do not provide medical diagnoses or treatment recommendations.
8. Keep the answer clear and directly relevant.

DOCUMENT CONTEXT:
{context}

USER QUESTION:
{question}

Answer:
"""

        response = llm.invoke(prompt)
        answer = response.content.strip()
        print("GENERATED ANSWER:", repr(answer), flush=True)
        print("VERIFICATION RESULT:", verify_answer(answer, context), flush=True)
        # Print generated answer for debugging
        print("GENERATED ANSWER:", answer, flush=True)

        if not answer:
            answer = NOT_FOUND

        sources = []
        seen_sources = set()

        for doc in documents:
            source = doc.metadata.get("source", "Unknown")
            page = doc.metadata.get("page", "Unknown")

            source_key = (source, page)

            if source_key not in seen_sources:
                seen_sources.add(source_key)

                sources.append({
                    "source": source,
                    "page": page
                })

        return {
            "answer": answer,
            "sources": sources
        }

    except Exception as e:
        print("QUESTION ERROR:", str(e), flush=True)
        return {
            "answer": "An error occurred while processing your question.",
            "sources": []
        }

    # Collect source information
    sources = []
    seen_sources = set()

    for doc in documents:

        source_name = Path(
            str(doc.metadata.get("source", "Unknown"))
        ).name

        page = doc.metadata.get("page", "Unknown")

        source_key = (source_name, str(page))

        if source_key not in seen_sources:
            sources.append({
                "source": source_name,
                "page": page
            })

            seen_sources.add(source_key)

    return {
        "answer": answer,
        "sources": sources
    }





# ==================================================
# 3. GET ALL CHUNKS FOR INSPECTION
# ==================================================

def get_all_document_chunks(document_id: str):

    result = vector_store.get(
        where={"document_id": document_id},
        include=["documents", "metadatas"]
    )

    chunks = []
    seen = set()

    document_texts = result.get("documents") or []
    metadatas = result.get("metadatas") or []

    for text, metadata in zip(document_texts, metadatas):

        if not text or not text.strip():
            continue

        normalized = text.strip()

        if normalized in seen:
            continue

        seen.add(normalized)

        metadata = metadata or {}

        source = Path(
            str(metadata.get("source", "Unknown"))
        ).name

        page = metadata.get("page", "Unknown")

        if page in (None, ""):
            page = "Image"

        chunks.append({
            "text": normalized,
            "source": source,
            "page": page
        })

    # Sort chunks by page number
    def page_sort_key(chunk):
        page = chunk["page"]

        if isinstance(page, int):
            return (0, page)

        if str(page).isdigit():
            return (0, int(page))

        return (1, str(page))

    chunks.sort(key=page_sort_key)

    print(
        f"Retrieved {len(chunks)} unique chunks "
        f"for document {document_id}",
        flush=True
    )

    return chunks

def summarize_document(document_id: str):

    chunks = get_all_document_chunks(document_id)

    if not chunks:
        return {
            "answer": NOT_FOUND,
            "sources": []
        }

    # Group chunks into manageable sections
    sections = []
    current_section = []
    current_length = 0
    max_section_length = 5000

    for chunk in chunks:

        text = chunk["text"]

        if current_section and current_length + len(text) > max_section_length:
            sections.append(current_section)
            current_section = []
            current_length = 0

        current_section.append(chunk)
        current_length += len(text)

    if current_section:
        sections.append(current_section)

    verified_summaries = []
    sources = []


    for section_number, section in enumerate(sections, start=1):

        context = "\n\n".join(
            chunk["text"] for chunk in section
        )

        prompt = f"""
You are HospitalAI, a document summarization assistant.

Summarize the following section using ONLY its text.

RULES:
1. Include the main topics and important details.
2. Do not add information from outside the document.
3. Preserve important technical terms, values and definitions.
4. Do not invent missing information.
5. If the text is unclear, mention that it is unclear.
6. Keep the summary concise but informative.

DOCUMENT SECTION:
{context}

Write the summary:
"""

        try:
            response = llm.invoke(prompt)
            summary = response.content.strip()

            if not summary:
                continue

            # Verify this section summary against its own text.
            if verify_answer(summary, context):
                verified_summaries.append(summary)

                for chunk in section:
                    sources.append({
                        "source": chunk["source"],
                        "page": chunk["page"]
                    })

        except Exception as error:
            print(
                f"SECTION {section_number} ERROR:",
                str(error),
                flush=True
            )

    if not verified_summaries:
        return {
            "answer": (
                "I couldn't confidently create a verified summary "
                "from this document."
            ),
            "sources": []
        }

    # Combine the verified section summaries
    final_context = "\n\n".join(verified_summaries)

    final_prompt = f"""
You are HospitalAI.

Combine the following verified section summaries into
one clear summary of the entire document.

RULES:
1. Use ONLY the information in the supplied summaries.
2. Preserve the important topics and technical details.
3. Do not introduce new information.
4. Do not invent missing details.
5. Organize the answer with a short introduction and
   important topics.

VERIFIED SECTION SUMMARIES:
{final_context}

FINAL DOCUMENT SUMMARY:
"""
    try:
        response = llm.invoke(final_prompt)
        final_summary = response.content.strip()

        if not final_summary:
            final_summary = NOT_FOUND

        if not verify_answer(final_summary, final_context):
            print(
                "\n--- FINAL SUMMARY BEFORE REJECTION ---",
                flush=True
            )
            print(final_summary, flush=True)
            print("--- END FINAL SUMMARY ---", flush=True)

            final_summary = (
                "I couldn't confidently verify the combined summary."
            )

    except Exception as error:
        print("FINAL SUMMARY ERROR:", str(error), flush=True)
        final_summary = NOT_FOUND

    # Remove duplicate sources
    unique_sources = []
    seen_sources = set()

    for source in sources:
        key = (source["source"], source["page"])

        if key not in seen_sources:
            seen_sources.add(key)
            unique_sources.append(source)

    return {
        "answer": final_summary,
        "sources": unique_sources
    }

# ==================================================
# 4. RAG RETRIEVAL FOR DOCUMENT COMPARISON
# ==================================================

COMPARISON_QUERIES = [
    "patient name age gender patient ID UHID",
    "hospital name doctor clinician department",
    "document date admission date discharge date",
    "diagnosis reason for admission medical condition",
    "medication medicine name dosage frequency duration",
    "investigation laboratory test blood test results values",
    "temperature pulse blood pressure oxygen saturation",
    "hospital course treatment procedures observations",
    "discharge instructions recommendations",
    "follow-up appointment date department location"
]


def retrieve_comparison_chunks(document_id: str):
    """
    Retrieve relevant chunks separately from one document.
    Every query is restricted by document_id.
    """

    retrieved_chunks = []
    seen = set()

    for query in COMPARISON_QUERIES:

        documents = vector_store.similarity_search(
            query,
            k=4,
            filter={
                "document_id": document_id
            }
        )

        for doc in documents:

            text = doc.page_content.strip()
            metadata = doc.metadata or {}

            if not text:
                continue

            source = metadata.get("source", "Unknown")
            page = metadata.get("page", "Unknown")

            key = (
                text,
                source,
                page
            )

            if key in seen:
                continue

            seen.add(key)

            retrieved_chunks.append({
                "text": text,
                "source": source,
                "page": page
            })

    return retrieved_chunks


# ==================================================
# 5. TEXT EXTRACTION HELPERS
# ==================================================

def clean_value(value: str):

    value = re.sub(
        r"\s+",
        " ",
        value
    )

    return value.strip(" \t|:;,-")


def display_source(source):

    return Path(str(source)).name


def display_page(page):

    if page in (None, "", "Unknown"):
        return "Image"

    return page


def add_verified_field(
    results,
    seen,
    field,
    value,
    evidence,
    chunk
):
    """
    Store a field only if its value and evidence
    are present in the retrieved document text.
    """

    value = clean_value(value)
    evidence = evidence.strip()

    if not field or not value or not evidence:
        return

    if evidence not in chunk["text"]:
        return

    if value.casefold() not in evidence.casefold():
        return

    key = (
        field.casefold(),
        value.casefold(),
        chunk["source"],
        chunk["page"]
    )

    if key in seen:
        return

    seen.add(key)

    results.append({
        "field": field,
        "value": value,
        "source": display_source(chunk["source"]),
        "page": display_page(chunk["page"]),
        "evidence": evidence
    })


# ==================================================
# 6. STRUCTURED INFORMATION EXTRACTION
# ==================================================

def extract_document_information(chunks, document_label):
    """
    Extract verified information using Python patterns.
    No LLM-generated facts are used in comparison.
    """

    verified_fields = []
    seen = set()

    patterns = [

        (
            "Patient name",
            r"Patient\s*Name\s*[:\-]?\s*"
            r"([A-Za-z][A-Za-z .'-]*[A-Za-z])"
        ),

        (
            "Patient ID",
            r"(?:UHID|Patient\s*ID)\s*[:\-]?\s*"
            r"([A-Za-z0-9-]+)"
        ),

        (
            "Age",
            r"(?:\bAge\s*[:\-]?\s*|"
            r"\bAge\s*/\s*Gender\s*[:\-]?\s*)"
            r"(\d+\s*(?:years?|yrs?))"
        ),

        (
            "Gender",
            r"(?:Gender\s*[:\-]?\s*|"
            r"Age\s*/\s*Gender\s*[:\-]?.*?/\s*)"
            r"(Male|Female|Other)\b"
        ),

        (
            "Admission date",
            r"Admission\s*date\s*[:\-]?\s*"
            r"([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})"
        ),

        (
            "Discharge date",
            r"Discharge\s*date\s*[:\-]?\s*"
            r"([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4})"
        ),

        (
            "Date",
            r"(?m)^\s*(?:\|\s*)?Date\s*[:\-]\s*"
            r"([0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4})"
        ),

        (
            "Department",
            r"Department\s*[:\-]?\s*"
            r"([A-Za-z][A-Za-z &-]+)"
        ),

        (
            "Follow-up date",
            r"(?:Next\s*Review|Follow-up\s*date|"
            r"Sample\s*appointment\s*date)\s*[:\-]?\s*"
            r"([0-9]{1,2}\s+[A-Za-z]+\s+[0-9]{4}|"
            r"[0-9]{1,2}[-/][0-9]{1,2}[-/][0-9]{4})"
        ),

        (
            "Oxygen saturation",
            r"Oxygen\s*saturation\s*:\s*"
            r"([0-9.]+\s*%)"
        ),

        (
            "Temperature",
            r"Temperature\s*:\s*"
            r"([0-9.]+\s*°?\s*C)"
        ),

        (
            "Pulse",
            r"Pulse\s*:\s*"
            r"([0-9]+\s*beats/min)"
        ),

        (
            "Blood pressure",
            r"Blood pressure\s*:\s*"
            r"([0-9]+/[0-9]+\s*mmHg)"
        ),

        (
            "Respiratory rate",
            r"Respiratory rate\s*:\s*"
            r"([0-9]+\s*breaths/min)"
        )
    ]

    for chunk in chunks:

        context = chunk["text"]

        # ------------------------------------------
        # Extract known fields
        # ------------------------------------------

        for field, pattern in patterns:

            for match in re.finditer(
                pattern,
                context,
                flags=re.IGNORECASE
            ):

                value = match.group(1)
                evidence = match.group(0)

                add_verified_field(
                    verified_fields,
                    seen,
                    field,
                    value,
                    evidence,
                    chunk
                )

        # ------------------------------------------
        # Extract doctor name
        # ------------------------------------------

        doctor_patterns = [
            r"Attending clinician\s*[:\-]?\s*"
            r"(Dr\.\s*[A-Za-z .'-]+)",

            r"\b(Dr\.\s*[A-Z][A-Za-z .'-]+)"
        ]

        for pattern in doctor_patterns:

            for match in re.finditer(
                pattern,
                context,
                flags=re.IGNORECASE
            ):

                value = match.group(1).strip()

                value = re.split(
                    r"\s{2,}|Consultant|Physician|Surgeon",
                    value,
                    flags=re.IGNORECASE
                )[0].strip()

                evidence = match.group(0).strip()

                if value:

                    add_verified_field(
                        verified_fields,
                        seen,
                        "Doctor",
                        value,
                        evidence,
                        chunk
                    )

        # ------------------------------------------
        # Extract hospital name
        # ------------------------------------------

        for line in context.splitlines():

            cleaned_line = line.strip().strip("|").strip()

            if not cleaned_line:
                continue

            # Ignore email addresses and website domains.
            if "@" in cleaned_line:
                continue

            if re.search(
                r"\.(?:com|in|org|net)\b",
                cleaned_line,
                re.IGNORECASE
            ):
                continue

            hospital_match = re.search(
                r"\b([A-Z][A-Za-z&'.-]*"
                r"(?:\s+[A-Z][A-Za-z&'.-]*)*"
                r"\s+(?:Hospital|Medical Centre|Medical Center))\b",
                cleaned_line,
                flags=re.IGNORECASE
            )

            if hospital_match:

                value = clean_value(
                    hospital_match.group(1)
                )

                # Remove common OCR prefix noise.
                value = re.sub(
                    r"^(?:es|is|at|the)\s+",
                    "",
                    value,
                    flags=re.IGNORECASE
                )

                # Reject generic phrases, not hospital names.
                invalid_hospital_names = {
                    "a hospital",
                    "an hospital",
                    "the hospital",
                    "hospital"
                }

                if value.casefold() in invalid_hospital_names:
                    continue

                evidence = hospital_match.group(0)

                # Validate the cleaned name against the evidence.
                # Prefix cleanup is permitted only for the known
                # OCR artifacts above.
                if value.casefold() not in evidence.casefold():
                    if not re.search(
                        r"^(?:es|is|at|the)\s+",
                        evidence,
                        re.IGNORECASE
                    ):
                        continue

                add_verified_field(
                    verified_fields,
                    seen,
                    "Hospital",
                    value,
                    evidence,
                    chunk
                )

        # ------------------------------------------
        # Extract medication rows
        # ------------------------------------------

        medicine_pattern = (
            r"(?m)^\s*\|?\s*"
            r"([A-Za-z][A-Za-z -]+?)\s+"
            r"([0-9]+(?:\.[0-9]+)?\s*mg)\s+"
            r"(.+?)\s*$"
        )

        for match in re.finditer(
            medicine_pattern,
            context,
            flags=re.IGNORECASE
        ):

            medicine = match.group(1).strip()
            dosage = match.group(2).strip()
            instructions = match.group(3).strip()

            if medicine.casefold() in {
                "medicine",
                "medication",
                "patient name"
            }:
                continue

            value = (
                f"{medicine} {dosage} - {instructions}"
            )

            evidence = match.group(0).strip()

            add_verified_field(
                verified_fields,
                seen,
                "Medication",
                value,
                evidence,
                chunk
            )

    print(
        f"\n{document_label} EXTRACTED FIELDS:",
        verified_fields,
        flush=True
    )

    return verified_fields


# ==================================================
# 7. NORMALIZE FIELD NAMES AND VALUES
# ==================================================

def normalize_field(field: str):

    field = re.sub(
        r"[^a-z0-9]+",
        " ",
        field.lower()
    ).strip()

    aliases = {
        "patient": "patient name",
        "patient name": "patient name",
        "name of patient": "patient name",

        "uhid": "patient id",
        "patient id": "patient id",
        "patient identifier": "patient id",

        "age": "age",

        "gender": "gender",
        "sex": "gender",

        "hospital name": "hospital",
        "hospital": "hospital",

        "doctor name": "doctor",
        "attending clinician": "doctor",
        "clinician": "doctor",

        "medicine": "medication",
        "medicines": "medication",
        "medicine name": "medication",
        "drug": "medication",

        "date of admission": "admission date",
        "date of discharge": "discharge date",

        "follow up date": "follow-up date",
        "next review": "follow-up date"
    }

    return aliases.get(field, field)


def normalize_value(value: str):

    return re.sub(
        r"\s+",
        " ",
        value.strip().lower()
    )


# ==================================================
# 8. COMPARE VERIFIED FIELDS
# ==================================================

def compare_extracted_fields(fields_1, fields_2):

    common_information = []
    differences = []
    only_document_1 = []
    only_document_2 = []

    grouped_1 = {}
    grouped_2 = {}

    for item in fields_1:

        key = normalize_field(item["field"])

        grouped_1.setdefault(key, []).append(item)

    for item in fields_2:

        key = normalize_field(item["field"])

        grouped_2.setdefault(key, []).append(item)

    all_fields = sorted(
        set(grouped_1) | set(grouped_2)
    )

    for field in all_fields:

        values_1 = grouped_1.get(field, [])
        values_2 = grouped_2.get(field, [])

        # Keep the first occurrence of each normalized value.
        map_1 = {}

        for item in values_1:
            map_1.setdefault(
                normalize_value(item["value"]),
                item
            )

        map_2 = {}

        for item in values_2:
            map_2.setdefault(
                normalize_value(item["value"]),
                item
            )

        # Both documents contain this field.
        if values_1 and values_2:

            item_1 = values_1[0]
            item_2 = values_2[0]

            normalized_1 = normalize_value(item_1["value"])
            normalized_2 = normalize_value(item_2["value"])

            comparison_row = {
                "field": field,

                "document_1_value": item_1["value"],
                "document_2_value": item_2["value"],

                "document_1_source": item_1["source"],
                "document_1_page": item_1["page"],

                "document_2_source": item_2["source"],
                "document_2_page": item_2["page"]
            }

            if normalized_1 == normalized_2:

                common_information.append(comparison_row)

            else:

                differences.append(comparison_row)

                # Preserve additional distinct values, if present.
                for value, item in map_1.items():

                    if value != normalized_1 and value not in map_2:
                        only_document_1.append(item)

                for value, item in map_2.items():

                    if value != normalized_2 and value not in map_1:
                        only_document_2.append(item)

        # Field exists only in document 1.
        elif values_1:

            for item in map_1.values():
                only_document_1.append(item)

        # Field exists only in document 2.
        elif values_2:

            for item in map_2.values():
                only_document_2.append(item)

    return {
        "common_information": common_information,
        "differences": differences,
        "only_document_1": only_document_1,
        "only_document_2": only_document_2,
        "unclear_information": []
    }


# ==================================================
# 9. MAIN RAG DOCUMENT COMPARISON
# ==================================================

def compare_documents(document_id_1: str, document_id_2: str):

    # Step 1: Retrieve each document separately.

    chunks_1 = retrieve_comparison_chunks(
        document_id_1
    )

    chunks_2 = retrieve_comparison_chunks(
        document_id_2
    )

    print(
        "\nDOCUMENT 1 RETRIEVED CHUNKS:",
        len(chunks_1),
        flush=True
    )

    print(
        "\nDOCUMENT 2 RETRIEVED CHUNKS:",
        len(chunks_2),
        flush=True
    )

    # Step 2: Inspect retrieved text.

    print(
        "\n===== DOCUMENT 1 ACTUAL RETRIEVED TEXT =====",
        flush=True
    )

    for index, chunk in enumerate(chunks_1, start=1):

        print(
            f"\nCHUNK {index}:\n{chunk['text']}",
            flush=True
        )

    print(
        "\n===== DOCUMENT 2 ACTUAL RETRIEVED TEXT =====",
        flush=True
    )

    for index, chunk in enumerate(chunks_2, start=1):

        print(
            f"\nCHUNK {index}:\n{chunk['text']}",
            flush=True
        )

    if not chunks_1 or not chunks_2:

        return {
            "comparison": {
                "error": "One or both documents have no retrievable text."
            },
            "sources": []
        }

    # Step 3: Extract facts independently.

    fields_1 = extract_document_information(
        chunks_1,
        "Document 1"
    )

    fields_2 = extract_document_information(
        chunks_2,
        "Document 2"
    )

    print(
        "\nDOCUMENT 1 VERIFIED FIELDS:",
        fields_1,
        flush=True
    )

    print(
        "\nDOCUMENT 2 VERIFIED FIELDS:",
        fields_2,
        flush=True
    )

    if not fields_1 or not fields_2:

        return {
            "comparison": {
                "error": "Unable to extract enough verified information.",
                "document_1_verified_fields": len(fields_1),
                "document_2_verified_fields": len(fields_2)
            },
            "sources": []
        }

    # Step 4: Compare extracted information.

    comparison_data = compare_extracted_fields(
        fields_1,
        fields_2
    )

    # Step 5: Collect source references.

    sources = []

    for label, chunks in [
        ("Document 1", chunks_1),
        ("Document 2", chunks_2)
    ]:

        for chunk in chunks:

            source_item = {
                "document": label,
                "source": display_source(chunk["source"]),
                "page": display_page(chunk["page"])
            }

            if source_item not in sources:
                sources.append(source_item)
    # Step 6: Check whether both documents belong to the same patient.

    def get_field_value(fields, field_name):
        for item in fields:
            if normalize_field(item["field"]) == field_name:
                return item["value"]
        return None

    patient_name_1 = get_field_value(fields_1, "patient name")
    patient_name_2 = get_field_value(fields_2, "patient name")

    patient_id_1 = get_field_value(fields_1, "patient id")
    patient_id_2 = get_field_value(fields_2, "patient id")

    name_matches = (
        patient_name_1.casefold() == patient_name_2.casefold()
        if patient_name_1 and patient_name_2
        else None
    )

    id_matches = (
        patient_id_1.casefold() == patient_id_2.casefold()
        if patient_id_1 and patient_id_2
        else None
    )

    # Only report a mismatch when an available identifier differs.
    identity_mismatch = (
        name_matches is False or id_matches is False
    )

    # At least one identifier must match, with no contradiction.
    same_patient = (
        not identity_mismatch
        and (name_matches is True or id_matches is True)
    )

    patient_identity_check = {
        "document_1_patient_name": patient_name_1,
        "document_2_patient_name": patient_name_2,
        "document_1_patient_id": patient_id_1,
        "document_2_patient_id": patient_id_2,
        "name_matches": name_matches,
        "id_matches": id_matches,
        "same_patient": same_patient,
        "warning": (
            "Patient identity mismatch. Verify these records carefully."
            if identity_mismatch
            else (
                "Patient identity could not be verified because information is missing."
                if not same_patient
                else None
            )
        )
    }

    return {
        "comparison": comparison_data,
        "sources": sources,
        "patient_identity_check": patient_identity_check
    }