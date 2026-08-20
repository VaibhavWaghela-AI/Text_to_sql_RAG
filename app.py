# --- File: app.py ---

import streamlit as st
import pandas as pd

# --- Import your logic functions from logic.py ---
try:
    from text_to_sql import run_query_pipeline, run_ragas_evaluation
except ImportError as e:
    st.error(f"Error importing logic.py: {e}")
    st.stop()

# -----------------------------------------------------------------
# --- 1. STREAMLIT UI ---
# -----------------------------------------------------------------

st.set_page_config(layout="wide")
st.title("Text-to-SQL Query Engine 🚀")

# --- Sidebar for Ragas Evaluation ---
with st.sidebar:
    st.header("Project Evaluation")
    st.write("Click the button to run the Ragas evaluation on the test dataset.")
    if st.button("Run Ragas Evaluation"):
        with st.spinner("Running Ragas... This may take a moment."):
            try:
                eval_results = run_ragas_evaluation()
                st.success("Evaluation Complete!")
                st.json(eval_results) # Display results as a clean JSON
            except Exception as e:
                st.error(f"Ragas evaluation failed: {e}")

# --- Main App Interface ---
with st.form("query_form"):
    user_question = st.text_area(
        "Ask a question about your data:",
        placeholder="e.g., What are the total sales for the 'acme' company?",
        height=100
    )
    submit_button = st.form_submit_button("Run Query")

# -----------------------------------------------------------------
# --- 2. APP LOGIC (This runs when the button is clicked) ---
# -----------------------------------------------------------------

if submit_button and user_question:
    with st.spinner("Processing your request..."):
        
        # --- Call your logic file ---
        results = run_query_pipeline(user_question)
        
        # --- Check for errors ---
        if "error" in results:
            st.error(f"An error occurred: {results['error']}")
        
        # --- Display results ---
        else:
            if "sql_query" in results:
                with st.container(border=True):
                    st.subheader("Generated SQL Query")
                    st.code(results["sql_query"], language="sql")
            
            if "data" in results:
                with st.container(border=True):
                    st.subheader("Data Results")
                    st.dataframe(results["data"])
            
            if "final_answer" in results:
                with st.container(border=True):
                    st.subheader("Final Answer")
                    st.write(results["final_answer"])
            
else:
    st.info("Enter a question in the box above and click 'Run Query' to start.")