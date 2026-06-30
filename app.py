import tempfile
from pathlib import Path

import streamlit as st

from office_document_checker import analyze_document, extract_text_from_file, load_knowledge_base


st.set_page_config(page_title="Office Document Checker", page_icon="📄", layout="centered")

st.title("Office Document Checker")
st.write("Upload an office document or paste its text to review it against a local knowledge base.")

with st.sidebar:
    st.header("Settings")
    knowledge_base_path = st.text_input("Knowledge base folder", value="sample_kb")
    st.caption("Example: sample_kb")

uploaded_file = st.file_uploader("Upload document", type=["txt", "md", "docx", "pdf"])
document_text = st.text_area("Or paste document text", height=250)

if st.button("Analyze document", type="primary"):
    if uploaded_file is not None:
        suffix = Path(uploaded_file.name).suffix.lower()
        with tempfile.TemporaryDirectory() as tmpdir:
            temp_path = Path(tmpdir) / uploaded_file.name
            temp_path.write_bytes(uploaded_file.getvalue())
            document_text = extract_text_from_file(temp_path)
    elif document_text.strip():
        document_text = document_text.strip()
    else:
        st.error("Please upload a document or paste text first.")
        st.stop()

    knowledge_base = load_knowledge_base(Path(knowledge_base_path))
    result = analyze_document(document_text, knowledge_base)

    st.success("Analysis complete")
    st.subheader("Summary")
    st.write(result.get("summary", ""))

    st.subheader("Findings")
    for idx, finding in enumerate(result.get("findings", []), start=1):
        with st.expander(f"{idx}. {finding.get('issue', 'Finding')}"):
            st.write(f"**Severity:** {finding.get('severity', 'unknown')}")
            st.write(f"**Evidence:** {finding.get('evidence', '')}")

    st.subheader("Recommended actions")
    for action in result.get("recommended_actions", []):
        st.write(f"- {action}")

    st.subheader("Confidence")
    st.write(result.get("confidence", "unknown"))
