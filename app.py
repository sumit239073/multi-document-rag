import os
import tempfile

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    PyPDFLoader,
    Docx2txtLoader,
    TextLoader
)
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS



# =========================================================
# CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="RAG Assistant",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# ENVIRONMENT
# =========================================================

load_dotenv()

groq_api_key = os.getenv("GROQ_API_KEY")

if not groq_api_key:
    st.error("GROQ_API_KEY is missing. Please check your .env file.")
    st.stop()

client = Groq(api_key=groq_api_key)

@st.cache_resource
def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )

# =========================================================
# CUSTOM CSS
# =========================================================

st.markdown(
    """
    <style>

    /* Main container */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 1200px;
    }

    /* Header */
    .main-title {
        font-size: 2.5rem;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }

    .subtitle {
        font-size: 1.05rem;
        opacity: 0.7;
        margin-bottom: 2rem;
    }

    /* Status card */
    .status-card {
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid rgba(128, 128, 128, 0.25);
        margin-bottom: 20px;
    }

    /* Source card */
    .source-card {
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid rgba(128, 128, 128, 0.25);
        margin-top: 8px;
        margin-bottom: 8px;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        padding-top: 1.5rem;
    }

    /* Hide Streamlit footer */
    footer {
        visibility: hidden;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# =========================================================
# HEADER
# =========================================================

st.markdown(
    '<div class="main-title">📚 RAG Assistant</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">'
    'Chat with your documents using Retrieval-Augmented Generation.'
    '</div>',
    unsafe_allow_html=True
)


# =========================================================
# SESSION STATE
# =========================================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "vectorstore" not in st.session_state:
    st.session_state.vectorstore = None

if "uploaded_file_names" not in st.session_state:
    st.session_state.uploaded_file_names = []


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.header("📁 Documents")

    uploaded_files = st.file_uploader(
        "Upload your documents",
        type=["pdf", "docx", "txt"],
        accept_multiple_files=True
    )

    st.caption("Supported formats: PDF, DOCX, TXT")

    if uploaded_files:

        current_file_names = [
            file.name for file in uploaded_files
        ]

        # Process documents only when uploaded files change
        if current_file_names != st.session_state.uploaded_file_names:

            with st.spinner("Processing documents..."):

                all_chunks = []

                for uploaded_file in uploaded_files:

                    file_extension = os.path.splitext(
                        uploaded_file.name
                    )[1].lower()

                    # Create temporary file
                    with tempfile.NamedTemporaryFile(
                        delete=False,
                        suffix=file_extension
                    ) as temp_file:

                        temp_file.write(
                            uploaded_file.getvalue()
                        )

                        temp_path = temp_file.name

                    # Select loader
                    if file_extension == ".pdf":

                        loader = PyPDFLoader(temp_path)

                    elif file_extension == ".docx":

                        loader = Docx2txtLoader(temp_path)

                    elif file_extension == ".txt":

                        loader = TextLoader(temp_path)

                    else:
                        continue

                    # Load document
                    documents = loader.load()

                    # Preserve original filename
                    for document in documents:
                        document.metadata["source"] = uploaded_file.name

                    # Split documents
                    text_splitter = RecursiveCharacterTextSplitter(
                        chunk_size=1000,
                        chunk_overlap=200
                    )

                    chunks = text_splitter.split_documents(
                        documents
                    )

                    all_chunks.extend(chunks)

                    # Remove temporary file
                    os.remove(temp_path)

                # Create embeddings
           
           
                embeddings = get_embeddings()

                # Create FAISS vector store
                vectorstore = FAISS.from_documents(
                    all_chunks,
                    embeddings
                )

                st.session_state.vectorstore = vectorstore
                st.session_state.uploaded_file_names = current_file_names

                # Reset chat when documents change
                st.session_state.messages = []

    # -----------------------------------------------------
    # Show uploaded files
    # -----------------------------------------------------

    if uploaded_files:

        st.divider()

        st.subheader("Uploaded files")

        for file in uploaded_files:
            st.write(f"📄 {file.name}")

        st.success(
            f"{len(uploaded_files)} document(s) ready"
        )

    else:

        st.info(
            "Upload one or more documents to start chatting."
        )


# =========================================================
# STATUS
# =========================================================

if st.session_state.vectorstore:

    st.markdown(
        """
        <div class="status-card">
        🟢 <strong>Knowledge base ready</strong>
        — Your documents are ready for questions.
        </div>
        """,
        unsafe_allow_html=True
    )

else:

    st.markdown(
        """
        <div class="status-card">
        ⚪ <strong>No documents loaded</strong>
        — Upload documents from the sidebar.
        </div>
        """,
        unsafe_allow_html=True
    )


# =========================================================
# CHAT HISTORY
# =========================================================

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        # Show sources for assistant messages
        if (
            message["role"] == "assistant"
            and "sources" in message
            and message["sources"]
        ):

            with st.expander("📚 Sources"):

                for source in message["sources"]:

                    st.write(
                        f"📄 {source}"
                    )


# =========================================================
# CHAT INPUT
# =========================================================

query = st.chat_input(
    "Ask a question about your documents..."
)


if query:

    # Make sure documents exist
    if st.session_state.vectorstore is None:

        st.warning(
            "Please upload documents before asking a question."
        )

        st.stop()

    # -----------------------------------------------------
    # User message
    # -----------------------------------------------------

    st.session_state.messages.append(
        {
            "role": "user",
            "content": query
        }
    )

    with st.chat_message("user"):
        st.markdown(query)

    # -----------------------------------------------------
    # Retrieve documents
    # -----------------------------------------------------

    with st.chat_message("assistant"):

        with st.spinner("🔍 Searching your documents..."):

            results = st.session_state.vectorstore.similarity_search(
                query,
                k=8
            )

        # -------------------------------------------------
        # Build context
        # -------------------------------------------------

        context = "\n\n".join(
            result.page_content
            for result in results
        )

        # -------------------------------------------------
        # Get sources
        # -------------------------------------------------

        sources = []

        for result in results:

            source = result.metadata.get(
                "source",
                "Unknown source"
            )

            page = result.metadata.get(
                "page"
            )

            if page is not None:

                source_text = (
                    f"{source} — Page {page + 1}"
                )

            else:

                source_text = source

            if source_text not in sources:
                sources.append(source_text)

        # -------------------------------------------------
        # Groq
        # -------------------------------------------------

        with st.spinner("🤖 Generating answer..."):

            response = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a helpful document assistant. "
                            "Answer the user's question using only "
                            "the provided context. "
                            "If the answer cannot be found in the "
                            "context, clearly say that you don't "
                            "know based on the provided documents. "
                            "Do not invent information."
                        )
                    },
                    {
                        "role": "user",
                        "content": f"""
Context:

{context}

Question:

{query}
"""
                    }
                ],
                temperature=0.2
            )

            answer = response.choices[0].message.content

        # -------------------------------------------------
        # Display answer
        # -------------------------------------------------

        st.markdown(answer)

        # -------------------------------------------------
        # Display sources
        # -------------------------------------------------

        if sources:

            with st.expander("📚 Sources"):

                for source in sources:
                    st.write(f"📄 {source}")

    # -----------------------------------------------------
    # Save assistant response
    # -----------------------------------------------------

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": answer,
            "sources": sources
        }
    )