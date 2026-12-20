
from pathlib import Path
from uuid import uuid4, UUID

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Depends
)

from fastapi import Depends
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi.security import OAuth2PasswordBearer
from auth import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)
from schemas import SignupRequest, LoginRequest, TokenResponse
import models
from database import get_db

from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, SessionLocal
import models

from ingest.pdf_loader import load_and_split_pdf
from ingest.image_loader import extract_text_from_image
from ingest.vector_store import store_documents, delete_document_vectors
from chains.rag_chain import ask_question, compare_documents, summarize_document

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login"
)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    payload = decode_access_token(token)

    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired login. Please log in again."
        )

    user_id = payload.get("sub")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token."
        )

    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token."
        )

    user = (
        db.query(models.User)
        .filter(models.User.id == user_id)
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User account not found."
        )

    return user
# --------------------------------------------------
# APP INITIALIZATION
# --------------------------------------------------

app = FastAPI(
    title="HospitalAI",
    description="AI-powered Hospital Document Assistant",
    version="1.1.0"
)

models.Base.metadata.create_all(bind=engine)


# Authentication

@app.post("/api/auth/signup")
def signup(
    user_data: SignupRequest,
    db: Session = Depends(get_db)
):
    existing_user = (
        db.query(models.User)
        .filter(models.User.email == user_data.email)
        .first()
    )

    if existing_user:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    user = models.User(
        full_name=user_data.full_name,
        email=user_data.email,
        hashed_password=hash_password(user_data.password)
    )

    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    return {
        "message": "Account created successfully",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email
        }
    }


@app.post("/api/auth/login", response_model=TokenResponse)
def login(
    user_data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = (
        db.query(models.User)
        .filter(models.User.email == user_data.email)
        .first()
    )

    if not user or not verify_password(
        user_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        {"sub": str(user.id)}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# --------------------------------------------------
# DIRECTORIES AND FILE TYPES
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR.parent / "data" / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

PDF_EXTENSION = ".pdf"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | {PDF_EXTENSION}

MAX_FILE_SIZE = 20 * 1024 * 1024



def categorize_document(documents):
    """Classify a medical document using keyword scores."""

    text = " ".join(
        doc.page_content for doc in documents
    ).lower()

    categories = {
        "Discharge summary": [
            "discharge summary",
            "discharge diagnosis",
            "date of discharge",
            "discharge instructions",
            "condition at discharge",
            "hospital course"
        ],

        "Prescription": [
            "prescription",
            "prescribed medication",
            "medication dosage",
            "tablet",
            "capsule",
            "take one tablet",
            "frequency of medication"
        ],

        "Blood test": [
            "haemoglobin",
            "hemoglobin",
            "cbc",
            "platelet count",
            "white blood cell",
            "red blood cell",
            "blood glucose",
            "complete blood count"
        ],

        "X-ray": [
            "x-ray",
            "x ray",
            "radiograph",
            "radiography"
        ],

        "MRI": [
            "mri",
            "magnetic resonance imaging"
        ],

        "CT scan": [
            "ct scan",
            "computed tomography"
        ]
    }

    scores = {}

    for category, keywords in categories.items():
        scores[category] = sum(
            1 for keyword in keywords
            if keyword in text
        )

    best_category = max(scores, key=scores.get)

    if scores[best_category] == 0:
        return "Other medical document"

    return best_category


def find_document_file(document_id: str):
    """Find an uploaded PDF or image using its document ID."""

    for extension in ALLOWED_EXTENSIONS:
        file_path = UPLOAD_DIR / f"{document_id}{extension}"

        if file_path.is_file():
            return file_path

    return None


# --------------------------------------------------
# DATABASE SESSION
# --------------------------------------------------

def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------

class QuestionRequest(BaseModel):
    question: str
    document_id: str
    conversation_id: int | None = None
class CompareRequest(BaseModel):
    document_id_1: str
    document_id_2: str


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/api/health")
def health_check():
    return {
        "status": "HospitalAI backend is running"
    }


# --------------------------------------------------
# GET ALL UPLOADED DOCUMENTS
# --------------------------------------------------

@app.get("/api/documents")
def get_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    documents = []

    # Fetch only documents belonging to the logged-in user
    user_documents = (
        db.query(models.Document)
        .filter(models.Document.user_id == current_user.id)
        .all()
    )

    for document_record in user_documents:

        file_path = (
            UPLOAD_DIR /
            f"{document_record.id}.{document_record.file_type}"
        )

        if not file_path.is_file():
            continue

        documents.append({
            "document_id": document_record.id,
            "filename": document_record.display_name,
            "category": document_record.category,
            "original_filename": document_record.original_filename,
            "file_type": document_record.file_type,
            "size": document_record.file_size
        })

    return documents


# --------------------------------------------------
# UPLOAD PDF OR IMAGE
# --------------------------------------------------

@app.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
current_user: models.User = Depends(get_current_user)
    
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, JPG, JPEG, PNG and WEBP files are allowed."
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must be less than 20 MB."
        )

    # Validate the file signature.
    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )
    else:
        try:
            from PIL import Image
            import io

            with Image.open(io.BytesIO(content)) as image:
                image.verify()

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid or corrupted image file."
            )

    document_id = uuid4().hex
    file_path = UPLOAD_DIR / f"{document_id}{extension}"

    try:
        file_path.write_bytes(content)

        # Process PDF or image.
        if extension == PDF_EXTENSION:

            documents = load_and_split_pdf(str(file_path))

        else:

            extracted_text = extract_text_from_image(str(file_path))

            original_document = Document(
                page_content=extracted_text,
                metadata={
                    "source": file_path.name,
                    "file_type": "image"
                }
            )

            splitter = RecursiveCharacterTextSplitter(
                chunk_size=1000,
                chunk_overlap=150
            )

            documents = splitter.split_documents(
                [original_document]
            )

        if not documents:
            raise HTTPException(
                status_code=400,
                detail="No readable text found in the uploaded file."
            )

        # Store PDF or OCR chunks in ChromaDB.
        store_documents(documents, document_id)

        # Automatically identify document category
        category = categorize_document(documents)

        print("DETECTED DOCUMENT CATEGORY:", category, flush=True)


        # Save document information in SQLite
        
                # Save document information in SQLite
        db.add(
            models.Document(
                id=document_id,
                user_id=current_user.id,
                original_filename=file.filename,
                display_name=Path(file.filename).stem,
                file_type=extension.replace(".", ""),
                file_size=len(content),
                category=category
            )
        )

        db.commit()

        return {
            "message": "Document uploaded and processed successfully.",
            "document_id": document_id,
            "filename": file.filename,
            "file_type": extension.replace(".", ""),
            "category": category,
            "chunks": len(documents)
        }

    except HTTPException:
        file_path.unlink(missing_ok=True)
        raise

    except Exception as error:
        file_path.unlink(missing_ok=True)
        print("UPLOAD ERROR:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to process the uploaded document."
        )


# --------------------------------------------------
# ASK QUESTIONS AND SAVE CHAT HISTORY
# --------------------------------------------------

@app.post("/api/ask")
def ask_document(
    request: QuestionRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Enter a question."
        )

    try:
        document_id = UUID(request.document_id).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )
        # Verify document ownership
    document_record = (
        db.query(models.Document)
        .filter(
            models.Document.id == document_id,
            models.Document.user_id == current_user.id
        )
        .first()
    )

    if not document_record:
        raise HTTPException(
            status_code=404,
            detail="Document not found in your account."
        )

    file_path = find_document_file(document_id)

    if not file_path:
        raise HTTPException(
            status_code=404,
            detail="Selected document was not found."
        )

    conversation = None

    if request.conversation_id is not None:

        conversation = (
    db.query(models.Conversation)
    .filter(
        models.Conversation.id == request.conversation_id,
        models.Conversation.document_id == document_id,
        models.Conversation.user_id == current_user.id
    )
    .first()
)

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found for this document."
            )

    try:
        result = ask_question(
            request.question,
            document_id
        )

        if conversation is not None:

            db.add(
                models.Message(
                    conversation_id=conversation.id,
                    role="user",
                    content=request.question
                )
            )

            db.add(
                models.Message(
                    conversation_id=conversation.id,
                    role="assistant",
                    content=result["answer"]
                )
            )

            db.commit()

        return result

    except Exception as error:
        db.rollback()
        print("QUESTION ERROR:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to process your question."
        )
@app.get("/api/documents/{document_id}/summary")
def get_document_summary(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    try:
        document_id = UUID(document_id).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

    document_record = (
        db.query(models.Document)
        .filter(
            models.Document.id == document_id,
            models.Document.user_id == current_user.id
        )
        .first()
    )

    if not document_record:
        raise HTTPException(
            status_code=404,
            detail="Document not found in your account."
        )

    try:
        result = summarize_document(document_id)

        return result

    except Exception as error:
        print("SUMMARY API ERROR:", str(error), flush=True)

        raise HTTPException(
            status_code=500,
            detail="Unable to summarize the document."
        )

# --------------------------------------------------
# CREATE NEW CONVERSATION
# --------------------------------------------------

@app.post("/api/conversations")
def create_conversation(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    try:
        document_id = UUID(document_id).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

    # Verify document ownership
    document_record = (
        db.query(models.Document)
        .filter(
            models.Document.id == document_id,
            models.Document.user_id == current_user.id
        )
        .first()
    )

    if not document_record:
        raise HTTPException(
            status_code=404,
            detail="Document not found in your account."
        )

    if not find_document_file(document_id):
        raise HTTPException(
            status_code=404,
            detail="Document file not found."
        )

    # Create conversation for the logged-in user
    conversation = models.Conversation(
        user_id=current_user.id,
        title="New Conversation",
        document_id=document_id
    )

    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return {
        "conversation_id": conversation.id,
        "title": conversation.title,
        "document_id": conversation.document_id
    }
# --------------------------------------------------
# GET ALL CONVERSATIONS
# --------------------------------------------------

@app.get("/api/conversations")
def get_conversations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    conversations = (
        db.query(models.Conversation)
        .filter(
            models.Conversation.user_id == current_user.id
        )
        .order_by(models.Conversation.created_at.desc())
        .all()
    )

    return [
        {
            "conversation_id": conversation.id,
            "title": conversation.title,
            "document_id": conversation.document_id,
            "created_at": conversation.created_at
        }
        for conversation in conversations
    ]

# --------------------------------------------------
# GET MESSAGES FROM A CONVERSATION
# --------------------------------------------------
@app.get("/api/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    conversation = (
        db.query(models.Conversation)
        .filter(
            models.Conversation.id == conversation_id,
            models.Conversation.user_id == current_user.id
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    return {
        "conversation_id": conversation.id,
        "title": conversation.title,
        "document_id": conversation.document_id,
        "messages": [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at
            }
            for message in conversation.messages
        ]
    }
# --------------------------------------------------
# PREVIEW UPLOADED PDF
# --------------------------------------------------

@app.get("/api/documents/{document_id}/preview")
def preview_pdf(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    try:
        document_id = UUID(document_id).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

    # Verify document ownership
    document_record = (
        db.query(models.Document)
        .filter(
            models.Document.id == document_id,
            models.Document.user_id == current_user.id
        )
        .first()
    )

    if not document_record:
        raise HTTPException(
            status_code=404,
            detail="Document not found in your account."
        )

    file_path = UPLOAD_DIR / f"{document_id}.pdf"

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="PDF not found."
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=file_path.name,
        content_disposition_type="inline"
    )

# --------------------------------------------------
# DELETE DOCUMENT
# --------------------------------------------------

@app.delete("/api/documents/{document_id}")
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    try:
        document_id = UUID(document_id).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

        # Verify document ownership
    document_record = (
        db.query(models.Document)
        .filter(
            models.Document.id == document_id,
            models.Document.user_id == current_user.id
        )
        .first()
    )

    if not document_record:
        raise HTTPException(
            status_code=404,
            detail="Document not found in your account."
        )

    file_path = find_document_file(document_id)

    if not file_path:
        raise HTTPException(
            status_code=404,
            detail="Document file not found."
        )

    try:
        # Remove vectors from ChromaDB.
        delete_document_vectors(document_id)

        # Remove associated conversations and messages.
        conversations = (
            db.query(models.Conversation)
            .filter(
                models.Conversation.document_id == document_id
            )
            .all()
        )

        
        for conversation in conversations:
            db.delete(conversation)

               # Delete document information from SQLite
        db.delete(document_record)

        db.commit()


        # Remove uploaded file.
        file_path.unlink()

        return {
            "message": "Document and associated chat history deleted successfully."
        }

    except Exception as error:
        db.rollback()
        print("DELETE ERROR:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to delete the document."
        )
    
# --------------------------------------------------
# COMPARE TWO UPLOADED DOCUMENTS
# --------------------------------------------------

@app.post("/api/compare")
def compare_uploaded_documents(
    request: CompareRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):

    # Validate document IDs
    try:
        document_id_1 = UUID(request.document_id_1).hex
        document_id_2 = UUID(request.document_id_2).hex
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid document ID."
        )

        # Both documents must be different
    if document_id_1 == document_id_2:
        raise HTTPException(
            status_code=400,
            detail="Please select two different documents."
        )

    # Verify that both documents belong to the current user
    owned_documents = (
        db.query(models.Document)
        .filter(
            models.Document.id.in_([
                document_id_1,
                document_id_2
            ]),
            models.Document.user_id == current_user.id
        )
        .all()
    )

    if len(owned_documents) != 2:
        raise HTTPException(
            status_code=404,
            detail="One or both documents were not found in your account."
        )

    # Check whether both uploaded files exist
    if not find_document_file(document_id_1):
        raise HTTPException(
            status_code=404,
            detail="First document was not found."
        )

    if not find_document_file(document_id_2):
        raise HTTPException(
            status_code=404,
            detail="Second document was not found."
        )

    try:
        result = compare_documents(
            document_id_1,
            document_id_2
        )

        return result

    except Exception as error:
        print("COMPARISON ERROR:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to compare the documents."
        )

