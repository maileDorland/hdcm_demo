import streamlit as st
import pandas as pd
import sqlite3
import ollama
import re

connection = sqlite3.connect("db.db")
@st.cache_data
def load_data():
    df = pd.read_csv("data.csv")
    df.to_sql("Chocolate", connection, if_exists="replace", index=False)

load_data()

# schema of csv used for context in LLM 
schema = """
    Table: Chocolate
    Columns: Item (text),UK (integer),France (integer),USA (integer),Germany (integer)
    """

def nl_to_sql(question):
    prompt = f"""
    You are a SQL generator. Use the table 'Chocolate'. Given the schema: {schema}
    Write a single SQL SELECT statement to answer: "{question}"
    Return ONLY the raw SQL code. No markdown, no backticks, no explanations.
    """

    response = ollama.chat(
        model="mistral",
        messages=[{"role": "user", "content": prompt}]
    )

    raw_content = response['message']['content']
    return check_sql_syntax(raw_content)

def query_suggestions(question):
    prompt = f"""
    Based on the database schema: {schema} and the user's question: "{question}",
    suggest 3 short follow-up NL queries to explore the data further.
    Return ONLY a numbered list. No conversational text.
    """
    response = ollama.chat(
        model="mistral",
        messages=[{"role": "user", "content": prompt}]
    )

    return check_syntax_suggestions(response['message']['content'])

def check_sql_syntax(text):
    # Removes extra text and markdowns from LLM
    text = re.sub(r"```sql|```", "", text).strip()
    match = re.search(r"(SELECT [^;]+;?)", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    else:
        return text.strip()

def check_syntax_suggestions(text):
    # Clean LLM response into list of strings
    lines = text.split("\n")
    cleaned = []

    for line in lines:
        # number list, bullet points, and white space 
        # reference: https://bayrees.wordpress.com/2018/03/12/regular-expression-to-remove-bullets-from-the-tex/
        clean_line = re.sub(r"^[\d\.\-\*•\s]+", "", line).strip()
        if len(clean_line) > 5:
            cleaned.append(clean_line)
    return cleaned[:3]

# UI using Streamlit
# reference: https://www.geeksforgeeks.org/python/a-beginners-guide-to-streamlit/
st.set_page_config(page_title="DataDazzle", layout="wide")
st.title("DataDazzle: Intellegent Data Exploration Through NL")

if "user_query" not in st.session_state:
    st.session_state["user_query"] = ""

def set_query(q):
    st.session_state["user_query"] = q

query = st.text_input("Ask a question about the data:", key="user_query")

if query:
    sql = nl_to_sql(query)
    st.subheader("Generated SQL")
    st.code(sql, language="sql")

    try:
        result_df = pd.read_sql_query(sql, connection)
        st.subheader("Data Results")
        st.dataframe(result_df, use_container_width=True)
    except Exception as e:
        st.error(f"Error executing SQL: {e}")
        result_df= None

    st.subheader("Visualization")
    if result_df is not None and not result_df.empty:
        numeric_cols = result_df.select_dtypes(include=['number']).columns
        if len(numeric_cols) > 0:
            st.bar_chart(result_df)
        else:
            st.info("No numeric data available for charting")

    st.subheader("Suggested Follow-up NL")
    suggestions = query_suggestions(query)
    for s in suggestions:
        st.button(s, on_click=set_query, args=(s,))
