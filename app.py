import tempfile
from pathlib import Path

import streamlit as st

from office_document_checker import analyze_document, extract_text_from_file, load_knowledge_base


st.set_page_config(page_title="Office Document Checker", page_icon=":page_facing_up:", layout="centered")

DEFAULT_SETTINGS = {
    "knowledge_base_path": "sample_kb",
    "document_text_height": 250,
    "show_report_details": True,
}


def initialize_settings() -> None:
    for key, value in DEFAULT_SETTINGS.items():
        st.session_state.setdefault(key, value)


def render_sidebar() -> str:
    with st.sidebar:
        st.header("Office Document Checker")
        page = st.radio("Page", ["Document checker", "Settings"], label_visibility="collapsed")
        st.divider()
        st.caption(f"Knowledge base: {st.session_state.knowledge_base_path}")
    return page


def render_document_checker() -> None:
    st.title("Office Document Checker")
    st.write("Upload an office document or paste its text to review it against a local knowledge base.")

    uploaded_file = st.file_uploader("Upload document", type=["txt", "md", "docx", "pdf"])
    document_text = st.text_area("Or paste document text", height=st.session_state.document_text_height)

    if st.button("Analyze document", type="primary"):
        if uploaded_file is not None:
            with tempfile.TemporaryDirectory() as tmpdir:
                temp_path = Path(tmpdir) / uploaded_file.name
                temp_path.write_bytes(uploaded_file.getvalue())
                document_text = extract_text_from_file(temp_path)
        elif document_text.strip():
            document_text = document_text.strip()
        else:
            st.error("Please upload a document or paste text first.")
            st.stop()

        knowledge_base = load_knowledge_base(Path(st.session_state.knowledge_base_path))
        result = analyze_document(document_text, knowledge_base)

        st.success("Analysis complete")
        st.subheader("Summary")
        st.write(result.get("summary", ""))

        st.subheader("Findings")
        for idx, finding in enumerate(result.get("findings", []), start=1):
            title = f"{idx}. {finding.get('issue', 'Finding')}"
            if st.session_state.show_report_details:
                with st.expander(title, expanded=True):
                    st.write(f"**Severity:** {finding.get('severity', 'unknown')}")
                    st.write(f"**Evidence:** {finding.get('evidence', '')}")
            else:
                severity = str(finding.get("severity", "unknown")).title()
                st.write(f"- **{severity}**: {finding.get('issue', 'Finding')}")

        st.subheader("Recommended actions")
        for action in result.get("recommended_actions", []):
            st.write(f"- {action}")

        st.subheader("Confidence")
        st.write(result.get("confidence", "unknown"))


def render_settings() -> None:
    st.title("Settings")
    st.write("Adjust how the document checker loads references and displays review results.")

    with st.form("settings_form"):
        knowledge_base_path = st.text_input(
            "Knowledge base folder",
            value=st.session_state.knowledge_base_path,
            help="Folder containing .txt, .md, or .rst reference files.",
        )
        document_text_height = st.slider(
            "Pasted document box height",
            min_value=150,
            max_value=600,
            value=st.session_state.document_text_height,
            step=25,
        )
        show_report_details = st.toggle(
            "Expand finding details by default",
            value=st.session_state.show_report_details,
        )

        saved = st.form_submit_button("Save settings", type="primary")

    if saved:
        st.session_state.knowledge_base_path = knowledge_base_path.strip() or DEFAULT_SETTINGS["knowledge_base_path"]
        st.session_state.document_text_height = document_text_height
        st.session_state.show_report_details = show_report_details
        st.success("Settings saved")

    st.subheader("Knowledge base status")
    knowledge_base_folder = Path(st.session_state.knowledge_base_path)
    if knowledge_base_folder.exists():
        reference_files = [
            path
            for path in knowledge_base_folder.rglob("*")
            if path.is_file() and path.suffix.lower() in {".txt", ".md", ".rst"}
        ]
        st.write(f"Found {len(reference_files)} reference file(s).")
    else:
        st.warning("The selected knowledge base folder does not exist yet.")

    if st.button("Reset to defaults"):
        for key, value in DEFAULT_SETTINGS.items():
            st.session_state[key] = value
        st.rerun()


initialize_settings()
selected_page = render_sidebar()

if selected_page == "Settings":
    render_settings()
else:
    render_document_checker()
