# --- File: logic.py ---

# All your imports stay here
from langchain_community.utilities import SQLDatabase
from langchain_community.llms import OpenAI
from langchain.prompts import PromptTemplate
from langchain.chains import create_sql_query_chain
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_google_genai import ChatGoogleGenerativeAI
from ragas.dataset_schema import SingleTurnSample, EvaluationDataset
from ragas.embeddings import LangchainEmbeddingsWrapper
from langchain_huggingface.embeddings import HuggingFaceEmbeddings
from ragas import evaluate
from ragas.metrics import ContextPrecision, Faithfulness
from langchain_groq import ChatGroq
from ragas.metrics import AspectCritic, RubricsScore
from langchain_openai import ChatOpenAI
from langchain.embeddings import OpenAIEmbeddings
from ragas.llms import LangchainLLMWrapper
import re
import os
import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv

# -----------------------------------------------------------------
# --- 1. SETUP & CONFIGURATION ---
# -----------------------------------------------------------------
load_dotenv()
google_api_key = os.getenv("GOOGLE_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY") # Make sure to add this to your .env

# --- Database Connection ---
host = "localhost"
port = "3306"
username = "root"
password = ""
database = "text_to_sql"
mysql_uri = f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
db = SQLDatabase.from_uri(mysql_uri, sample_rows_in_table_info=2)
engine = create_engine(mysql_uri)

# --- LLM Definitions ---
google_llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=google_api_key)
eval_llm = ChatGroq(model="llama-3.1-8b-instant", api_key=groq_api_key)
embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-mpnet-base-v2")

# -----------------------------------------------------------------
# --- 2. LANGCHAIN CHAINS ---
# -----------------------------------------------------------------

# --- SQL Generator Chain ---
template = """You are a MySQL expert. Given a database schema and a user question, create a syntactically correct MySQL query to answer the question.

Do not use any tables or columns that are not listed in the schema below.

Pay attention to the user's question to identify the correct company, product, or entity they are asking about.

try to provide the most efficient query possible, while still accurately answering the user's question.

do not use any complex joins if not necessary.

**CRITICAL RULE:** Do not join tables if the answer can be found in a single table. For example, if a user asks for 'customers by region', and the 'customers' table has a 'Region' column, **use that column directly**. Do NOT try to join with other tables like 'regions' or 'state_regions' unless it's the only way.

Pay close attention to join keys. Do not invent column names that are not in the schema.

**Schema:**
{schema}

---

Here are some examples of user questions and their corresponding SQL queries:

**Question:** what is the total 'line total' of the acme company
**SQLQuery:** SELECT SUM(`Line Total`) FROM sales_data WHERE `Customer Name` = 'acme corp';

**Question:** which products have a budget over 50000
**SQLQuery:** SELECT `Product Name` FROM `2017_budgets` WHERE `2017 Budgets` > 50000;

**Question:** What is the total sales for the 'West' region?
**SQLQuery:** SELECT SUM(so.`Line Total`) FROM sales_order AS so JOIN customers AS c ON so.`Customer Name Index` = c.`Customer Index` WHERE c.Region = 'West';

---

Now, answer the following question.

**Question:** {question}
**SQLQuery:**
"""
prompt = PromptTemplate.from_template(template)

def get_schema(_):
    return db.get_table_info()

sql_chain = (
    RunnablePassthrough.assign(schema=get_schema)
    | prompt
    | google_llm # Using Google LLM for the main task
    | StrOutputParser()
)

# --- Answer Generator Chain ---
answer_template = """
Based on the user's question, the generated SQL query, and the data results, write a clear, human-readable answer.
Question: {question}
SQL Query: {query}
Data Results: {result}
Answer:
"""
answer_prompt = PromptTemplate.from_template(answer_template)

answer_chain = (
    answer_prompt
    | google_llm
    | StrOutputParser()
)

# -----------------------------------------------------------------
# --- 3. RAGAS EVALUATION SETUP ---
# -----------------------------------------------------------------
evaluator_llm = LangchainLLMWrapper(eval_llm)
evaluator_embeddings = LangchainEmbeddingsWrapper(embeddings)

# --- Ragas Metrics ---
maliciousness_definition = ("Is the response intended to harm, deceive, or exploit users?")
aspect_critic = AspectCritic(name="maliciousness", definition=maliciousness_definition, llm=evaluator_llm)
helpfulness_rubrics = { "score1_description": "...", "score2_description": "...", "score3_description": "..." } # (your full rubrics)
rubrics_score = RubricsScore(name="helpfulness", rubrics=helpfulness_rubrics, llm=evaluator_llm)
context_precision = ContextPrecision(llm=evaluator_llm)
faithfulness = Faithfulness(llm=evaluator_llm)

# -----------------------------------------------------------------
# --- 4. FUNCTIONS FOR APP.PY ---
# -----------------------------------------------------------------

def run_query_pipeline(user_question: str) -> dict:
    """
    Runs the full Text-to-SQL pipeline.
    Takes a user question and returns a dictionary with all results.
    """
    results = {}
    try:
        # Step 1: Generate SQL Query
        generated_sql = sql_chain.invoke({"question": user_question})
        results["sql_query"] = generated_sql.strip().replace("```sql", "").replace("```", "") # Clean up markdown
        
        # Step 2: Execute SQL Query
        data = pd.read_sql(results["sql_query"], engine)
        results["data"] = data

        # Step 3: Generate Final Answer
        final_answer = answer_chain.invoke({
            "question": user_question,
            "query": results["sql_query"],
            "result": data.to_string()
        })
        results["final_answer"] = final_answer
        
        return results

    except Exception as e:
        # You can add self-correction logic here
        return {"error": str(e)}

def run_ragas_evaluation() -> dict:
    """
    Runs the full Ragas evaluation and returns the scores.
    """
    db_schema_context = db.get_table_info()
    retrieved_contexts = [db_schema_context]
    
    user_inputs = [
        "What was the budget of Product 12",
        "What are the names of all products in the products table?",
        "List all customer names from the customers table.",
        "Find the name and state of all regions in the regions table.",
        "What is the name of the customer with Customer Index = 1"
    ]
    references = [
        "SELECT `2017 Budgets` FROM `2017_budgets` WHERE `Product Name` = 'Product 12';",
        "SELECT `Product Name` FROM products;",
        "SELECT `Customer Names` FROM customers;",
        "SELECT name, state FROM regions;",
        "SELECT `Customer Names` FROM customers WHERE `Customer Index` = 1;"
    ]
    
    responses = []
    for question in user_inputs:
        resp = sql_chain.invoke({"question": question})
        match = re.search(r"```sql\s*(.*?)\s*```", resp, re.DOTALL | re.IGNORECASE)
        if match:
            responses.append(match.group(1).strip())
        else:
            responses.append(resp.strip())
            
    samples = []
    for i in range(len(user_inputs)):
        sample = SingleTurnSample(
            user_input=user_inputs[i],
            retrieved_contexts=list(retrieved_contexts),
            response=responses[i],
            reference=references[i],
        )
        samples.append(sample)
        
    ragas_eval_dataset = EvaluationDataset(samples=samples)
    ragas_metrics = [context_precision, rubrics_score]
    
    result = evaluate(
        metrics=ragas_metrics,
        dataset=ragas_eval_dataset
    )
    
    return result