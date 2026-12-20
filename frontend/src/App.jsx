

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  LayoutDashboard,
  FileText,
  MessageSquare,
  Settings,
  Bell,
  ArrowUpRight,
  UploadCloud,
  Clock3,
  ShieldCheck,
  Menu,
  X,
  HeartPulse,
  Sparkles,
  Plus,
  RefreshCw,
  CalendarDays,
  HardDrive,
  AlertCircle,
  GitCompare,
} from "lucide-react";

import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const navigation = [
  { name: "Dashboard", icon: LayoutDashboard },
  { name: "My Documents", icon: FileText },
  { name: "AI Assistant", icon: MessageSquare },
  { name: "Compare Documents", icon: GitCompare },
];

function formatFileSize(bytes = 0) {
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDate(dateString) {
  if (!dateString) return "Recently uploaded";

  return new Date(dateString).toLocaleString("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function App() {
    // Authentication
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authPage, setAuthPage] = useState("login");
  const [authToken, setAuthToken] = useState(
    localStorage.getItem("hospitalai_token") || ""
  );
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState("");
    const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authMessage, setAuthMessage] = useState("");
    // Handle Login and Signup
  const handleAuth = async (event) => {
    event.preventDefault();

    try {
      const endpoint =
        authPage === "login" ? "login" : "signup";

      const response = await fetch(
        `${API_URL}/api/auth/${endpoint}`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            full_name: fullName,
            email: email,
            password: password,
          }),
        }
      );
    const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Authentication failed");
      }

      if (authPage === "signup") {
        setAuthPage("login");
        setAuthMessage("Account created! Please log in.");
      } else {
        localStorage.setItem(
          "hospitalai_token",
          result.access_token
        );

        setAuthToken(result.access_token);
        setCurrentUser(result.user);
        setIsAuthenticated(true);
      }
    } catch (error) {
      setAuthMessage(error.message);
    }
  };
  function handleLogout() {
  localStorage.removeItem("hospitalai_token");

  setAuthToken("");
  setCurrentUser(null);
  setIsAuthenticated(false);

  setDocuments([]);
  setConversations([]);
  setMessages([]);
  setSelectedDocumentId("");
  setActiveConversationId(null);

  setPreviewDocument(null);
  setPdfPreviewUrl("");

  setAuthPage("login");
  setAuthMessage("");
}
  const [currentUser, setCurrentUser] = useState(null);
  const [activePage, setActivePage] = useState("Dashboard");
  const [mobileMenu, setMobileMenu] = useState(false);

  const [selectedFile, setSelectedFile] = useState(null);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [isUploading, setIsUploading] = useState(false);

  const [documents, setDocuments] = useState([]);
  const [searchTerm, setSearchTerm] = useState("");
  const [isLoadingDocuments, setIsLoadingDocuments] = useState(false);
  const [documentsError, setDocumentsError] = useState("");

  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [previewDocument, setPreviewDocument] = useState(null);

  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [isAsking, setIsAsking] = useState(false);
  const [chatError, setChatError] = useState("");

  // Conversation history
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [isLoadingConversations, setIsLoadingConversations] = useState(false);

  const [deletingDocumentId, setDeletingDocumentId] = useState("");
  const [deleteMessage, setDeleteMessage] = useState("");

  // Document comparison
  const [compareDocument1, setCompareDocument1] = useState("");
  const [compareDocument2, setCompareDocument2] = useState("");
  const [comparisonResult, setComparisonResult] = useState(null);
  const [isComparing, setIsComparing] = useState(false);
  const [comparisonError, setComparisonError] = useState("");

  // Search documents by filename
  const filteredDocuments = documents.filter((document) =>
    document.filename?.toLowerCase().includes(searchTerm.toLowerCase())
  );

  // Fetch documents from FastAPI
  const fetchDocuments = useCallback(async () => {
    setIsLoadingDocuments(true);
    setDocumentsError("");

    try {
      const response = await fetch(`${API_URL}/api/documents`, {
  headers: {
    Authorization: `Bearer ${authToken}`,
  },
});

      if (!response.ok) {
        throw new Error("Unable to load documents.");
      }

      const result = await response.json();
      setDocuments(Array.isArray(result) ? result : result.documents || []);
    } catch (error) {
      setDocumentsError(
        error.message || "Unable to connect to HospitalAI backend."
      );
    } finally {
      setIsLoadingDocuments(false);
    }
  }, [authToken]);

  // Load documents when application starts
  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  // Select the first available document by default
  useEffect(() => {
    if (
      documents.length > 0 &&
      !documents.some(
        (document) => document.document_id === selectedDocumentId
      )
    ) {
      setSelectedDocumentId(documents[0].document_id);
    }

    if (documents.length === 0 && selectedDocumentId) {
      setSelectedDocumentId("");
    }
  }, [documents, selectedDocumentId]);

  // Set default comparison documents
  useEffect(() => {
    if (documents.length >= 2) {
      const firstId = documents[0].document_id;
      const secondId = documents[1].document_id;

      setCompareDocument1((previous) =>
        documents.some((document) => document.document_id === previous)
          ? previous
          : firstId
      );

      setCompareDocument2((previous) =>
        documents.some((document) => document.document_id === previous) &&
        previous !== compareDocument1
          ? previous
          : secondId
      );
    } else {
      setCompareDocument1(documents[0]?.document_id || "");
      setCompareDocument2("");
    }
  }, [documents, compareDocument1]);

  // Upload a PDF document
  async function handleFile(event) {
    const file = event.target.files?.[0];

    if (!file) return;

    setUploadStatus(null);

    if (
      file.type !== "application/pdf" ||
      !file.name.toLowerCase().endsWith(".pdf")
    ) {
      setUploadStatus({
        type: "error",
        message: "Please select a valid PDF file.",
      });

      event.target.value = "";
      return;
    }

    if (file.size > 20 * 1024 * 1024) {
      setUploadStatus({
        type: "error",
        message: "PDF must be smaller than 20 MB.",
      });

      event.target.value = "";
      return;
    }

    setSelectedFile(file);
    setIsUploading(true);

    setUploadStatus({
      type: "loading",
      message: "Uploading and processing your document...",
    });

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(`${API_URL}/api/upload`, 
       {
  method: "POST",
  headers: {
    Authorization: `Bearer ${authToken}`,
  },
  body: formData,
});

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Document upload failed.");
      }

      setUploadStatus({
        type: "success",
        message: `Upload successful! ${result.chunks} text chunks created.`,
      });

      await fetchDocuments();
    } catch (error) {
      setUploadStatus({
        type: "error",
        message: error.message || "Unable to upload document.",
      });
    } finally {
      setIsUploading(false);
      event.target.value = "";
    }
  }

  // Delete a document
  async function handleDeleteDocument(document) {
    const confirmed = window.confirm(
      `Are you sure you want to permanently delete "${document.filename}"?`
    );

    if (!confirmed) return;

    setDeletingDocumentId(document.document_id);
    setDeleteMessage("");

    try {
      const response = await fetch(
        `${API_URL}/api/documents/${document.document_id}`,
        {
  method: "DELETE",
  headers: {
    Authorization: `Bearer ${authToken}`,
  },
}
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Unable to delete document.");
      }

      setDocuments((previous) =>
        previous.filter(
          (item) => item.document_id !== document.document_id
        )
      );

      if (selectedDocumentId === document.document_id) {
        setSelectedDocumentId("");
        setMessages([]);
        setQuestion("");
        setChatError("");
      }

      if (previewDocument?.document_id === document.document_id) {
        setPreviewDocument(null);
      }

      if (
        compareDocument1 === document.document_id ||
        compareDocument2 === document.document_id
      ) {
        setComparisonResult(null);
      }

      setDeleteMessage("Document deleted successfully.");
    } catch (error) {
      setDeleteMessage(error.message || "Unable to delete document.");
    } finally {
      setDeletingDocumentId("");
    }
  }

  // Open PDF preview
  async function handleViewPDF(document) {
  try {
    const response = await fetch(
      `${API_URL}/api/documents/${document.document_id}/preview`,
      {
        headers: {
          Authorization: `Bearer ${authToken}`,
        },
      }
    );

    if (!response.ok) {
      throw new Error("Unable to load PDF preview.");
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);

    setPdfPreviewUrl(url);
    setPreviewDocument(document);

  } catch (error) {
    setChatError(error.message);
  }
}

  // Load conversations for the selected document
  const fetchConversations = useCallback(async (documentId) => {
    if (!documentId) {
      setConversations([]);
      return;
    }

    setIsLoadingConversations(true);

    try {
      const response = await fetch(`${API_URL}/api/conversations`, {
  headers: {
    Authorization: `Bearer ${authToken}`,
  },
});

      if (!response.ok) {
        throw new Error("Unable to load conversation history.");
      }

      const result = await response.json();

      const filtered = result.filter(
        (conversation) => conversation.document_id === documentId
      );

      setConversations(filtered);
    } catch (error) {
      setChatError(error.message);
    } finally {
      setIsLoadingConversations(false);
    }
 }, [authToken]);

  // Load conversations whenever the selected document changes
  useEffect(() => {
    if (selectedDocumentId) {
      fetchConversations(selectedDocumentId);
    } else {
      setConversations([]);
    }

    setActiveConversationId(null);
    setMessages([]);
    setChatError("");
  }, [selectedDocumentId, fetchConversations]);

  // Create a new conversation
  async function handleNewConversation() {
    if (!selectedDocumentId || isAsking) return;

    try {
      const response = await fetch(
        `${API_URL}/api/conversations?document_id=${encodeURIComponent(
          selectedDocumentId
        )}`,
        {
  method: "POST",
  headers: {
    Authorization: `Bearer ${authToken}`,
  },
}
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Unable to create conversation.");
      }

      setActiveConversationId(result.conversation_id);
      setMessages([]);
      setQuestion("");
      setChatError("");

      await fetchConversations(selectedDocumentId);
    } catch (error) {
      setChatError(error.message);
    }
  }

  // Load an existing conversation and its messages
  async function handleSelectConversation(conversationId) {
    try {
      const response = await fetch(
  `${API_URL}/api/conversations/${conversationId}`,
  {
    headers: {
      Authorization: `Bearer ${authToken}`,
    },
  }
);

      const result = await response.json();

      if (!response.ok) {
        throw new Error(result.detail || "Unable to load conversation.");
      }

      setActiveConversationId(result.conversation_id);

      setMessages(
        result.messages.map((message) => ({
          role: message.role,
          content: message.content,
          sources: [],
        }))
      );

      setQuestion("");
      setChatError("");
    } catch (error) {
      setChatError(error.message);
    }
  }

  // Ask a question about the selected document
  async function handleAskQuestion(event) {
    event.preventDefault();

    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || !selectedDocumentId || isAsking) {
      return;
    }

    setMessages((previous) => [
      ...previous,
      { role: "user", content: trimmedQuestion },
    ]);

    setQuestion("");
    setIsAsking(true);
    setChatError("");

   
try {
  const response = await fetch(`${API_URL}/api/ask`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${authToken}`,
    },
    body: JSON.stringify({
      question: trimmedQuestion,
      document_id: selectedDocumentId,
      conversation_id: activeConversationId,
    }),
  });

  const result = await response.json();

  if (!response.ok) {
    throw new Error(result.detail || "Unable to get an answer.");
  }

  setMessages((previous) => [
    ...previous,
    {
      role: "assistant",
      content: result.answer || "No answer was returned.",
      sources: result.sources || [],
    },
  ]);
} catch (error) {
  setChatError(
    error.message || "Unable to connect to HospitalAI backend."
  );
} finally {
  setIsAsking(false);
}
  }


  // Clear conversation
  function handleClearChat() {
    if (isAsking) return;

    setMessages([]);
    setQuestion("");
    setChatError("");
  }

  // Compare two uploaded documents
  async function handleCompareDocuments(event) {
    event.preventDefault();

    if (!compareDocument1 || !compareDocument2) {
      setComparisonError("Please select both documents.");
      return;
    }

    if (compareDocument1 === compareDocument2) {
      setComparisonError("Please select two different documents.");
      return;
    }

    setIsComparing(true);
    setComparisonError("");
    setComparisonResult(null);

    try {
      const response = await fetch(`${API_URL}/api/compare`, {
        method: "POST",
        headers: {
  "Content-Type": "application/json",
  Authorization: `Bearer ${authToken}`,
},
        body: JSON.stringify({
          document_id_1: compareDocument1,
          document_id_2: compareDocument2,
        }),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          result.detail || "Document comparison failed."
        );
      }

      setComparisonResult(result);
    } catch (error) {
      setComparisonError(
        error.message || "Unable to compare documents."
      );
    } finally {
      setIsComparing(false);
    }
  }

  // Navigate between pages
  function openPage(page) {
    setActivePage(page);
    console.log("Opening page:", page);
    setMobileMenu(false);

    if (page === "My Documents" || page === "Compare Documents") {
      setDeleteMessage("");
      fetchDocuments();
    }
  }

  // Comparison categories
  const comparisonSections = [
    {
      key: "common_information",
      title: "Common Information",
      description: "Information found in both documents.",
    },
    {
      key: "differences",
      title: "Differences",
      description: "Information that differs between the documents.",
    },
    {
      key: "only_document_1",
      title: "Only in Document 1",
      description: "Information found only in the first document.",
    },
    {
      key: "only_document_2",
      title: "Only in Document 2",
      description: "Information found only in the second document.",
    },
    {
      key: "unclear_information",
      title: "Unclear Information",
      description: "Information that could not be confidently extracted.",
    },
  ];

  function getComparisonValue(item, primaryKey, fallbackKey) {
    return (
      item?.[primaryKey] ??
      item?.[fallbackKey] ??
      item?.value ??
      "—"
    );
  }

  function getComparisonSource(item, documentNumber) {
    const source =
      item?.[`document_${documentNumber}_source`] ??
      item?.source ??
      "";

    const page =
      item?.[`document_${documentNumber}_page`] ??
      item?.page;

    if (!source && page == null) return "—";

    return [
      source,
      page != null ? `Page ${page}` : "",
    ]
      .filter(Boolean)
      .join(" · ");
  }

return (
    <>
      {!isAuthenticated ? (
        <div className="auth-page">
          <div className="auth-card">
            <div className="auth-logo">
              <HeartPulse size={30} />
            </div>

            <h1>HospitalAI</h1>
            <p>Your intelligent healthcare document assistant</p>

            <div className="auth-tabs">
              <button
                type="button"
                onClick={() => {
                  setAuthPage("login");
                  setAuthMessage("");
                }}
                className={authPage === "login" ? "active" : ""}
              >
                Login
              </button>

              <button
                type="button"
                onClick={() => {
                  setAuthPage("signup");
                  setAuthMessage("");
                }}
                className={authPage === "signup" ? "active" : ""}
              >
                Sign Up
              </button>
            </div>

            <form onSubmit={handleAuth}>
              {authPage === "signup" && (
                <input
                  type="text"
                  placeholder="Full name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              )}

              <input
                type="email"
                placeholder="Email address"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />

              <input
                type="password"
                placeholder="Password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                minLength={8}
              />

              {authMessage && <p>{authMessage}</p>}

              <button type="submit" className="auth-submit">
                {authPage === "login" ? "Login" : "Create Account"}
              </button>
            </form>
          </div>
        </div>
      ) : (
        <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? "sidebar-open" : ""}`}>
        <div className="brand">
          <div className="brand-icon">
            <HeartPulse size={24} />
          </div>

          <div>
            <h2>
              Hospital<span>AI</span>
            </h2>
            <p>INTELLIGENT HEALTHCARE</p>
          </div>

          <button
            className="mobile-close"
            onClick={() => setMobileMenu(false)}
          >
            <X size={20} />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav className="navigation">
          {navigation.map((item) => {
            const Icon = item.icon;

            return (
              <button
                key={item.name}
                className={`nav-item ${
                  activePage === item.name ? "active" : ""
                }`}
                onClick={() => openPage(item.name)}
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="privacy-card">
            <ShieldCheck size={21} />
            <h4>Your privacy matters</h4>
            <p>
              Use fictional or anonymized documents during development.
            </p>
            <span>LOCAL DEVELOPMENT MODE</span>
          </div>

          <button
            className={`nav-item ${
              activePage === "Settings" ? "active" : ""
            }`}
            onClick={() => openPage("Settings")}
          >
            <Settings size={19} />
            <span>Settings</span>
          </button>

          <div className="profile">
            <div className="avatar">HA</div>
            <div>
  <h4>{currentUser?.full_name || "HospitalAI User"}</h4>
  <p>Personal workspace</p>

  <button
    type="button"
    onClick={handleLogout}
    className="logout-button"
  >
    Logout
  </button>
</div>
          </div>
        </div>
      </aside>

      <main className="main-content">
       <div
  style={{
    display: "block",
    position: "relative",
    zIndex: 1000,
    background: "#fff3a3",
    color: "#111",
    padding: "20px",
    margin: "20px",
    border: "2px solid red",
  }}
>
  
</div>
        <header className="topbar">
  <div className="topbar-left">
    <button
      className="mobile-menu"
      onClick={() => setMobileMenu(true)}
    >
      <Menu size={22} />
    </button>
  </div>
</header>

{/* Dashboard */}
{activePage === "Dashboard" && (
  <div className="dashboard-page">
    <section className="welcome-section">
      <div>
        <div className="eyebrow">
          <Sparkles size={15} />
          YOUR INTELLIGENT WORKSPACE
        </div>
                <h1>
                  Welcome to HospitalAI<span>.</span>
                </h1>

                <p>
                  Your hospital documents, organized and ready
                  for intelligent conversations.
                </p>
              </div>

              <div className="date-label">
                <Clock3 size={16} />
                Your document workspace
              </div>
            </section>

            <section className="stats-grid">
              <div className="stat-card">
                <div className="stat-top">
                  <span>Total documents</span>
                  <div className="stat-icon teal">
                    <FileText size={20} />
                  </div>
                </div>

                <h2>{documents.length.toString().padStart(2, "0")}</h2>
                <p>Your uploaded PDF documents</p>
              </div>

              <div className="stat-card">
                <div className="stat-top">
                  <span>Questions asked</span>
                  <div className="stat-icon purple">
                    <MessageSquare size={20} />
                  </div>
                </div>

                <h2>
                  {messages
                    .filter((message) => message.role === "user")
                    .length.toString()
                    .padStart(2, "0")}
                </h2>

                <p>Your AI conversations</p>
              </div>

              <div className="stat-card">
                <div className="stat-top">
                  <span>AI availability</span>
                  <div className="stat-icon green">
                    <Activity size={20} />
                  </div>
                </div>

                <h2 className="ready-text">Ready</h2>
                <p>Local AI setup configured</p>
              </div>
            </section>

            <section className="content-grid">
              <div className="upload-card">
                <div className="section-heading">
                  <div>
                    <h3>Upload documents</h3>
                    <p>Add a hospital PDF to begin.</p>
                  </div>

                  <div className="heading-icon">
                    <UploadCloud size={21} />
                  </div>
                </div>

                <label className="dropzone">
                  <input
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={handleFile}
                    disabled={isUploading}
                    hidden
                  />

                  <div className="upload-icon">
                    <UploadCloud size={29} />
                  </div>

                  <h4>
                    {isUploading
                      ? "Processing your document..."
                      : "Choose your PDF document"}
                  </h4>

                  <p>
                    or <span>browse files</span> from your computer
                  </p>

                  <small>PDF files only · Maximum 20 MB</small>
                </label>

                {selectedFile && (
                  <div className="selected-file">
                    <FileText size={19} />
                    <span>{selectedFile.name}</span>

                    {!isUploading && (
                      <button
                        onClick={() => {
                          setSelectedFile(null);
                          setUploadStatus(null);
                        }}
                      >
                        <X size={17} />
                      </button>
                    )}
                  </div>
                )}

                {uploadStatus && (
                  <div className={`upload-status ${uploadStatus.type}`}>
                    {uploadStatus.message}
                  </div>
                )}

                <div className="upload-note">
                  <ShieldCheck size={17} />
                  <span>Use anonymized documents for testing.</span>
                </div>
              </div>

              <div className="quick-card">
                <div className="section-heading">
                  <div>
                    <h3>Quick actions</h3>
                    <p>Get started with HospitalAI.</p>
                  </div>
                </div>

                <button
                  className="quick-action"
                  onClick={() => openPage("My Documents")}
                >
                  <div className="quick-icon teal">
                    <FileText size={20} />
                  </div>

                  <div>
                    <h4>My documents</h4>
                    <p>View your uploaded files</p>
                  </div>

                  <ArrowUpRight size={18} />
                </button>

                <button
                  className="quick-action"
                  onClick={() => openPage("AI Assistant")}
                >
                  <div className="quick-icon purple">
                    <Sparkles size={20} />
                  </div>

                  <div>
                    <h4>Ask AI assistant</h4>
                    <p>Explore your document information</p>
                  </div>

                  <ArrowUpRight size={18} />
                </button>

                <button
                  className="quick-action"
                  onClick={() => openPage("Compare Documents")}
                >
                  <div className="quick-icon teal">
                    <GitCompare size={20} />
                  </div>

                  <div>
                    <h4>Compare documents</h4>
                    <p>Find differences between two files</p>
                  </div>

                  <ArrowUpRight size={18} />
                </button>

                <div className="ai-tip">
                  <Sparkles size={19} />
                  <div>
                    <h4>Powered by local AI</h4>
                    <p>
                      Ask questions about information in your PDFs.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            <section className="recent-card">
              <div className="section-heading">
                <div>
                  <h3>Recent documents</h3>
                  <p>Your latest uploaded hospital documents.</p>
                </div>

                <button
                  className="view-all"
                  onClick={() => openPage("My Documents")}
                >
                  View all <ArrowUpRight size={16} />
                </button>
              </div>

              {documentsError ? (
                <div className="document-message error">
                  <AlertCircle size={19} />
                  {documentsError}
                </div>
              ) : isLoadingDocuments ? (
                <div className="document-message">
                  <RefreshCw size={19} />
                  Loading documents...
                </div>
              ) : documents.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon">
                    <FileText size={27} />
                  </div>

                  <h4>No documents yet</h4>
                  <p>
                    Upload your first PDF to start using HospitalAI.
                  </p>
                </div>
              ) : (
                <div className="document-list">
                  {documents.slice(0, 3).map((document) => (
                    <div
                      className="document-row"
                      key={document.document_id}
                    >
                      <div className="document-file-icon">
                        <FileText size={21} />
                      </div>

                      <div className="document-info">
                        <h4>{document.filename}</h4>
                        <p>{formatDate(document.uploaded_at)}</p>
                      </div>

                      <span className="document-size">
                        {formatFileSize(
                          document.size ?? document.size_bytes ?? 0
                        )}
                      </span>

                      <span className="document-status">Uploaded</span>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <footer className="footer">
              <span>© 2026 HospitalAI</span>
              <span>Intelligent document assistance</span>
            </footer>
          </div>
        )}

        {/* My Documents */}
        {activePage === "My Documents" && (
          <div className="documents-page">
            <section className="documents-heading">
              <div>
                <div className="eyebrow">
                  <FileText size={15} />
                  DOCUMENT LIBRARY
                </div>

                <h1>
                  My Documents<span>.</span>
                </h1>

                <p>
                  Manage your uploaded hospital PDF documents.
                </p>
              </div>

              <button
                className="refresh-button"
                onClick={fetchDocuments}
                disabled={isLoadingDocuments}
              >
                <RefreshCw size={17} />
                Refresh
              </button>
            </section>

            <section className="document-summary">
              <div className="document-summary-icon">
                <FileText size={23} />
              </div>

              <div>
                <span>Total uploaded documents</span>
                <h2>{documents.length}</h2>
              </div>
            </section>

            <section className="documents-table-card">
              <div className="section-heading">
                <div>
                  <h3>All documents</h3>
                  <p>Your uploaded PDF files appear here.</p>
                </div>

                <span className="document-count">
                  {documents.length} files
                </span>
              </div>

              <div className="document-search">
                <input
                  type="text"
                  placeholder="Search documents by filename..."
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                />
              </div>

              {deleteMessage && (
                <p className="delete-message">{deleteMessage}</p>
              )}

              {documentsError ? (
                <div className="document-message error">
                  <AlertCircle size={19} />
                  {documentsError}
                </div>
              ) : isLoadingDocuments && documents.length === 0 ? (
                <div className="document-message">
                  Loading your documents...
                </div>
              ) : documents.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon">
                    <FileText size={27} />
                  </div>

                  <h4>No documents found</h4>
                  <p>Upload a PDF from your dashboard.</p>

                  <button
                    className="primary-button"
                    onClick={() => openPage("Dashboard")}
                  >
                    <Plus size={17} />
                    Upload a document
                  </button>
                </div>
              ) : filteredDocuments.length === 0 ? (
                <div className="empty-state">
                  <div className="empty-icon">
                    <FileText size={27} />
                  </div>

                  <h4>No matching documents found</h4>
                  <p>Try searching with a different filename.</p>
                </div>
              ) : (
                <div className="documents-table">
                  <div className="documents-table-header">
                    <span>DOCUMENT</span>
                    <span>FILE SIZE</span>
                    <span>UPLOAD DATE</span>
                    <span>STATUS / ACTION</span>
                  </div>
{filteredDocuments.map((document) => (
  <div
    className="documents-table-row"
    key={document.document_id}
  >
    <div className="table-document-name">
      <div className="document-file-icon">
        <FileText size={21} />
      </div>

      <div>
        <h4>{document.filename}</h4>
        <p>{document.category || "Other medical document"}</p>
      </div>
    </div>

    <div className="table-detail">
      <HardDrive size={15} />
      {formatFileSize(
        document.size ?? document.size_bytes ?? 0
      )}
    </div>

    <div className="table-detail">
      <CalendarDays size={15} />
      {formatDate(document.uploaded_at)}
    </div>

    <div className="document-row-actions">
      <span className="document-status">Uploaded</span>

      <button
        type="button"
        className="view-document-button"
        onClick={() => handleViewPDF(document)}
      >
        <FileText size={15} />
        View PDF
      </button>

      <button
        type="button"
        className="delete-document-button"
        onClick={() => handleDeleteDocument(document)}
        disabled={
          deletingDocumentId === document.document_id
        }
      >
        {deletingDocumentId === document.document_id
          ? "Deleting..."
          : "Delete"}
      </button>
    </div>
  </div>
))}
   
                </div>
              )}
            </section>

            <div className="documents-privacy-note">
              <ShieldCheck size={18} />
              Use anonymized documents during development.
            </div>
          </div>
        )}

        {/* AI Assistant */}
        {activePage === "AI Assistant" && (
          <div className="assistant-page">
            <section className="assistant-heading">
              <div>
                <div className="eyebrow">
                  <Sparkles size={15} />
                  DOCUMENT INTELLIGENCE
                </div>

                <h1>
                  AI Assistant<span>.</span>
                </h1>

                <p>
                  Ask questions about your hospital PDF documents.
                </p>
              </div>
            </section>

            <section className="assistant-workspace">
              <div className="conversation-history">
                <div className="conversation-history-header">
                  <h3>Chat History</h3>

                  <button
                    type="button"
                    className="primary-button"
                    onClick={handleNewConversation}
                    disabled={!selectedDocumentId || isAsking}
                  >
                    <Plus size={16} />
                    New Chat
                  </button>
                </div>

                {isLoadingConversations ? (
                  <p>Loading conversations...</p>
                ) : conversations.length === 0 ? (
                  <p>No previous conversations.</p>
                ) : (
                  <div className="conversation-list">
                    {conversations.map((conversation) => (
                      <button
                        type="button"
                        key={conversation.conversation_id}
                        className={`conversation-item ${
                          activeConversationId ===
                          conversation.conversation_id
                            ? "active"
                            : ""
                        }`}
                        onClick={() =>
                          handleSelectConversation(
                            conversation.conversation_id
                          )
                        }
                      >
                        <MessageSquare size={16} />
                        <span>
                          {conversation.title || "New Conversation"}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="assistant-toolbar">
                <div>
                  <h3>Selected document</h3>
                  <p>Choose the PDF you want to ask questions about.</p>
                </div>

                <select
                  value={selectedDocumentId}
                  onChange={(event) => {
                    setSelectedDocumentId(event.target.value);
                    setMessages([]);
                    setQuestion("");
                    setChatError("");
                  }}
                  disabled={documents.length === 0 || isAsking}
                >
                  {documents.length === 0 ? (
                    <option value="">No documents available</option>
                  ) : (
                    documents.map((document) => (
                      <option
                        key={document.document_id}
                        value={document.document_id}
                      >
                        {document.filename}
                      </option>
                    ))
                  )}
                </select>

                <button
                  type="button"
                  className="chat-clear-button"
                  onClick={handleClearChat}
                  disabled={isAsking || messages.length === 0}
                >
                  Clear Chat
                </button>
              </div>

              <div className="chat-area">
                {documents.length === 0 ? (
                  <div className="assistant-empty">
                    <div className="assistant-empty-icon">
                      <FileText size={30} />
                    </div>

                    <h3>No documents uploaded yet.</h3>

                    <p>
                      Upload a PDF from your Dashboard before asking questions.
                    </p>

                    <button
                      className="primary-button"
                      onClick={() => openPage("Dashboard")}
                    >
                      <Plus size={17} />
                      Upload a document
                    </button>
                  </div>
                ) : messages.length === 0 ? (
                  <div className="assistant-empty">
                    <div className="assistant-empty-icon">
                      <Sparkles size={30} />
                    </div>

                    <h3>What would you like to know?</h3>

                    <p>
                      Ask HospitalAI to summarize or explain your selected PDF.
                    </p>

                    <div className="suggested-questions">
                      {[
                        "Summarize this document.",
                        "What are the main topics?",
                        "Explain the important points.",
                      ].map((suggestion) => (
                        <button
                          key={suggestion}
                          onClick={() => setQuestion(suggestion)}
                        >
                          {suggestion}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="chat-messages">
                    {messages.map((message, index) => (
                      <div
                        className={`chat-message ${message.role}`}
                        key={`${message.role}-${index}`}
                      >
                        <div className="chat-avatar">
                          {message.role === "assistant" ? (
                            <HeartPulse size={18} />
                          ) : (
                            "You"
                          )}
                        </div>

                        <div className="chat-message-content">
                          <span className="chat-sender">
                            {message.role === "assistant"
                              ? "HospitalAI"
                              : "You"}
                          </span>

                          <p>{message.content}</p>

                          {message.role === "assistant" &&
                            message.sources?.length > 0 && (
                              
<div className="chat-sources">
  <strong>
    <FileText size={15} />
    Source references
  </strong>

  {message.sources.map((source, sourceIndex) => (
    <div
      className="source-reference"
      key={`${source.source}-${source.page}-${sourceIndex}`}
    >
      <FileText size={15} />

      <div>
        <span className="source-filename">
          {source.source?.split(/[\\/]/).pop() || "Uploaded document"}
        </span>

        <small>Page {Number(source.page) + 1}</small>
      </div>
    </div>
  ))}
</div>

                            )}
                        </div>
                      </div>
                    ))}

                    {isAsking && (
                      <div className="chat-message assistant">
                        <div className="chat-avatar">
                          <HeartPulse size={18} />
                        </div>

                        <div className="chat-message-content">
                          <span className="chat-sender">HospitalAI</span>

                          <p>
                            Reading your document and preparing an answer...
                          </p>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {chatError && (
                <div className="chat-error">
                  <AlertCircle size={17} />
                  {chatError}
                </div>
              )}

              <form
                className="chat-input-area"
                onSubmit={handleAskQuestion}
              >
                <input
                  type="text"
                  placeholder="Ask a question about your selected PDF..."
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  disabled={documents.length === 0 || isAsking}
                />

                <button
                  type="submit"
                  className="chat-send-button"
                  disabled={
                    !question.trim() ||
                    !selectedDocumentId ||
                    isAsking
                  }
                >
                  {isAsking ? "Thinking..." : "Send"}
                  <ArrowUpRight size={18} />
                </button>
              </form>

              <p className="assistant-disclaimer">
                HospitalAI provides document-based explanations, not medical
                diagnosis or treatment advice. Verify important information
                with a qualified healthcare professional.
              </p>
            </section>
          </div>
        )}
                
        {activePage === "Compare Documents" && (
          <div className="comparison-page">
            <section className="comparison-heading">
              <div>
                <div className="eyebrow">
                  <GitCompare size={15} />
                  DOCUMENT INTELLIGENCE
                </div>

                <h1>
                  Compare Documents<span>.</span>
                </h1>

                <p>
                  Compare information extracted from two hospital documents.
                </p>
              </div>
            </section>

            <section className="comparison-selector-card">
              <div className="section-heading">
                <div>
                  <h3>Select documents</h3>
                  <p>Choose two different uploaded documents to compare.</p>
                </div>

                <div className="heading-icon">
                  <GitCompare size={21} />
                </div>
              </div>

              {documents.length < 2 ? (
                <div className="empty-state">
                  <div className="empty-icon">
                    <FileText size={27} />
                  </div>

                  <h4>Two documents are required</h4>
                  <p>
                    Upload at least two documents before starting a comparison.
                  </p>

                  <button
                    className="primary-button"
                    onClick={() => openPage("Dashboard")}
                  >
                    <Plus size={17} />
                    Upload a document
                  </button>
                </div>
              ) : (
                <form onSubmit={handleCompareDocuments}>
                  <div className="comparison-select-grid">
                    <div className="comparison-select-field">
                      <label htmlFor="compare-document-1">
                        Document 1
                      </label>

                      <select
                        id="compare-document-1"
                        value={compareDocument1}
                        onChange={(event) => {
                          setCompareDocument1(event.target.value);
                          setComparisonResult(null);
                          setComparisonError("");
                        }}
                      >
                        <option value="">Select first document</option>

                        {documents.map((document) => (
                          <option
                            key={document.document_id}
                            value={document.document_id}
                          >
                            {document.filename}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="comparison-select-field">
                      <label htmlFor="compare-document-2">
                        Document 2
                      </label>

                      <select
                        id="compare-document-2"
                        value={compareDocument2}
                        onChange={(event) => {
                          setCompareDocument2(event.target.value);
                          setComparisonResult(null);
                          setComparisonError("");
                        }}
                      >
                        <option value="">Select second document</option>

                        {documents.map((document) => (
                          <option
                            key={document.document_id}
                            value={document.document_id}
                          >
                            {document.filename}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {comparisonError && (
                    <div className="comparison-error">
                      <AlertCircle size={17} />
                      {comparisonError}
                    </div>
                  )}

                  <button
                    type="submit"
                    className="comparison-button"
                    disabled={isComparing}
                  >
                    {isComparing ? (
                      <>
                        <RefreshCw size={17} className="spinning" />
                        Comparing documents...
                      </>
                    ) : (
                      <>
                        <GitCompare size={17} />
                        Compare Documents
                      </>
                    )}
                  </button>
                </form>
              )}
            </section>

            {comparisonResult && (
              <div className="comparison-results">
                {/* Patient identity validation */}
                {comparisonResult.patient_identity_check && (
                  <section className="identity-card">
                    <div className="section-heading">
                      <div>
                        <h3>Patient Identity Check</h3>
                        <p>
                          Extracted patient identifiers from both documents.
                        </p>
                      </div>

                      <ShieldCheck size={23} />
                    </div>

                    {comparisonResult.patient_identity_check.same_patient ===
                    true ? (
                      <div className="identity-status success">
                        <ShieldCheck size={19} />
                        Extracted patient identifiers are consistent.
                      </div>
                    ) : comparisonResult.patient_identity_check.same_patient ===
                      false ? (
                      <div className="identity-status warning">
                        <AlertCircle size={19} />
                        Patient identity mismatch detected. Review these
                        documents carefully.
                      </div>
                    ) : (
                      <div className="identity-status neutral">
                        <AlertCircle size={19} />
                        Patient identity could not be fully checked because
                        some identifiers are missing.
                      </div>
                    )}

                    <div className="identity-grid">
                      <div>
                        <span>Document 1 patient</span>
                        <strong>
                          {comparisonResult.patient_identity_check
                            .document_1_patient_name || "Not found"}
                        </strong>
                      </div>

                      <div>
                        <span>Document 2 patient</span>
                        <strong>
                          {comparisonResult.patient_identity_check
                            .document_2_patient_name || "Not found"}
                        </strong>
                      </div>

                      <div>
                        <span>Document 1 patient ID</span>
                        <strong>
                          {comparisonResult.patient_identity_check
                            .document_1_patient_id || "Not found"}
                        </strong>
                      </div>

                      <div>
                        <span>Document 2 patient ID</span>
                        <strong>
                          {comparisonResult.patient_identity_check
                            .document_2_patient_id || "Not found"}
                        </strong>
                      </div>
                    </div>

                    {comparisonResult.patient_identity_check.warning && (
                      <p className="identity-warning-text">
                        {comparisonResult.patient_identity_check.warning}
                      </p>
                    )}
                  </section>
                )}

                {/* Comparison sections */}
                {comparisonSections.map((section) => {
                  const items =
                    comparisonResult.comparison?.[section.key] || [];

                  if (!Array.isArray(items) || items.length === 0) {
                    return null;
                  }

                  return (
                    <section
                      className="comparison-result-card"
                      key={section.key}
                    >
                      <div className="section-heading">
                        <div>
                          <h3>{section.title}</h3>
                          <p>{section.description}</p>
                        </div>

                        <span className="document-count">
                          {items.length} items
                        </span>
                      </div>

                      <div className="comparison-table-wrapper">
                        <table className="comparison-table">
                          <thead>
                            <tr>
                              <th>Information</th>
                              <th>Document 1</th>
                              <th>Document 2</th>
                              <th>Sources</th>
                            </tr>
                          </thead>

                          <tbody>
                            {items.map((item, index) => {
                              const isSingleDocument =
                                section.key === "only_document_1" ||
                                section.key === "only_document_2";

                              const document1Value =
                                section.key === "only_document_2"
                                  ? "—"
                                  : getComparisonValue(
                                      item,
                                      "document_1_value",
                                      "value"
                                    );

                              const document2Value =
                                section.key === "only_document_1"
                                  ? "—"
                                  : getComparisonValue(
                                      item,
                                      "document_2_value",
                                      "value"
                                    );

                              return (
                                <tr key={`${section.key}-${index}`}>
                                  <td>
                                    <strong>
                                      {item.field || item.label || "Information"}
                                    </strong>
                                  </td>

                                  <td>
                                    {isSingleDocument &&
                                    section.key === "only_document_1"
                                      ? item.value ?? "—"
                                      : document1Value}
                                  </td>

                                  <td>
                                    {isSingleDocument &&
                                    section.key === "only_document_2"
                                      ? item.value ?? "—"
                                      : document2Value}
                                  </td>

                                  <td>
                                    <div className="comparison-source">
                                      {section.key === "only_document_2" ? (
                                        <span>
                                          {getComparisonSource(item, 2)}
                                        </span>
                                      ) : section.key === "only_document_1" ? (
                                        <span>
                                          {getComparisonSource(item, 1)}
                                        </span>
                                      ) : (
                                        <>
                                          <span>
                                            D1: {getComparisonSource(item, 1)}
                                          </span>
                                          <span>
                                            D2: {getComparisonSource(item, 2)}
                                          </span>
                                        </>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  );
                })}

                {/* Source documents */}
                {Array.isArray(comparisonResult.sources) &&
                  comparisonResult.sources.length > 0 && (
                    <section className="comparison-result-card">
                      <div className="section-heading">
                        <div>
                          <h3>Source Documents</h3>
                          <p>
                            Documents and pages used during comparison.
                          </p>
                        </div>

                        <FileText size={21} />
                      </div>

                      <div className="comparison-source-list">
                        {comparisonResult.sources.map((source, index) => (
                          <div
                            className="comparison-source-item"
                            key={`${source.filename || source.source}-${index}`}
                          >
                            <FileText size={18} />

                            <div>
                              <strong>
                                {source.filename ||
                                  source.source ||
                                  "Uploaded document"}
                              </strong>

                              <span>
                                {source.page != null
                                  ? `Page ${source.page}`
                                  : source.page_label || "Source reference"}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}

                <p className="comparison-disclaimer">
                  HospitalAI compares information extracted from uploaded
                  documents. It does not verify medical accuracy, establish
                  patient identity, or provide diagnosis or treatment advice.
                  Always verify important information with a qualified
                  healthcare professional.
                </p>
              </div>
            )}
          </div>
        )}

       
{/* Settings */}
{activePage === "Settings" && (
  <div className="settings-page">
    <section className="settings-heading">
      <div>
        <div className="eyebrow">
          <Settings size={15} />
          WORKSPACE PREFERENCES
        </div>
        <h1>Settings<span>.</span></h1>
        <p>Manage your HospitalAI workspace, AI models and privacy.</p>
      </div>
      <div className="settings-version">
        <ShieldCheck size={17} />
        Local environment
      </div>
    </section>

    <section className="settings-overview">
      <div className="settings-overview-icon">
        <HeartPulse size={27} />
      </div>
      <div>
        <h3>HospitalAI workspace</h3>
        <p>Your document intelligence environment</p>
        <span>Version 1.1.0</span>
      </div>
      <div className="settings-local-badge">
        <span />
        Local AI
      </div>
    </section>

    <section className="settings-section">
      <div className="settings-section-heading">
        <div className="settings-section-icon">
          <Activity size={20} />
        </div>
        <div>
          <h3>AI Configuration</h3>
          <p>Models currently configured for document processing.</p>
        </div>
      </div>

      <div className="settings-info-grid">
        <div className="settings-info-card">
          <span>LANGUAGE MODEL</span>
          <h4>Llama 3.2:1b</h4>
          <p>Local Ollama inference</p>
        </div>
        <div className="settings-info-card">
          <span>EMBEDDING MODEL</span>
          <h4>Nomic Embed Text</h4>
          <p>Document vector embeddings</p>
        </div>
        <div className="settings-info-card">
          <span>VECTOR DATABASE</span>
          <h4>ChromaDB</h4>
          <p>Persistent local storage</p>
        </div>
      </div>
    </section>

    <section className="settings-section">
      <div className="settings-section-heading">
        <div className="settings-section-icon">
          <FileText size={20} />
        </div>
        <div>
          <h3>Document Preferences</h3>
          <p>Current document upload configuration.</p>
        </div>
      </div>

      <div className="settings-detail-list">
        <div>
          <span>Maximum upload size</span>
          <strong>20 MB</strong>
        </div>
        <div>
          <span>Currently supported format</span>
          <strong>PDF</strong>
        </div>
        <div>
          <span>Document processing</span>
          <strong>Text extraction and chunking</strong>
        </div>
      </div>
    </section>

    <section className="settings-section">
      <div className="settings-section-heading">
        <div className="settings-section-icon">
          <ShieldCheck size={20} />
        </div>
        <div>
          <h3>Privacy & Security</h3>
          <p>Understand how your development environment handles documents.</p>
        </div>
      </div>

      <div className="settings-security-card">
        <ShieldCheck size={23} />
        <div>
          <h4>Local processing environment</h4>
          <p>
            HospitalAI is configured to use local Ollama models and
            local document storage. Avoid uploading real patient
            information during development.
          </p>
        </div>
      </div>
    </section>

    <footer className="settings-footer">
      <span>HospitalAI · Intelligent Document Assistance</span>
      <span>Settings</span>
    </footer>
  </div>
)}

      </main>

      {/* In-app PDF preview */}
      {previewDocument && (
        <div className="pdf-preview-overlay">
          <div className="pdf-preview-panel">
            <div className="pdf-preview-header">
              <div>
                <h2>{previewDocument.filename}</h2>
                <p>PDF Preview</p>
              </div>

              <button
                type="button"
                className="pdf-preview-close"
                onClick={() => {
  setPreviewDocument(null);
  if (pdfPreviewUrl) {
    URL.revokeObjectURL(pdfPreviewUrl);
    setPdfPreviewUrl("");
  }
}}
              >
                <X size={20} />
                Close
              </button>
            </div>

            <iframe
              className="pdf-preview-frame"
              title={`Preview of ${previewDocument.filename}`}
              src={pdfPreviewUrl}
            />
          </div>
                </div>
      )}

      </div>
      )}
    </>
  );
}

export default App;
