# Text-to-SQL Query Engine

Ask questions about a sales database in plain English and get back the SQL query, the result table and a written answer.

Built with LangChain, Gemini 2.0 Flash, MySQL and Streamlit, with RAGAS used to check the quality of the generated SQL.

## How it works

1. **Schema as context:** the app reads the MySQL schema, plus 2 sample rows per table, and passes it to the LLM.
2. **SQL generation:** a few-shot prompt has Gemini 2.0 Flash write one MySQL query. The prompt tells it to use only real columns and to avoid joins when a single table answers the question.
3. **Execution:** the query runs on MySQL through SQLAlchemy and pandas.
4. **Answer:** a second chain turns the question, the query and the result rows into a short written answer.
5. **Evaluation:** a sidebar button runs RAGAS on 5 test questions with reference SQL, scored for context precision and a helpfulness rubric. Llama 3.1 8B on Groq acts as the judge.

## Dataset

The CSV files in this repo are loaded into a MySQL database named `text_to_sql`:

| Table | Contents |
| --- | --- |
| `sales_order` | Orders: date, channel, quantity, unit price, line total, cost |
| `customers` | Customer index and name |
| `products` | Product index and name |
| `regions` | US cities with state, population, income and area |
| `state_regions` | State code, state and US region |
| `2017_budgets` | Budget per product |

## Run it

```bash
pip install streamlit pandas sqlalchemy pymysql python-dotenv langchain langchain-community \
    langchain-google-genai langchain-groq langchain-huggingface langchain-openai ragas
```

1. Start MySQL locally, create a database called `text_to_sql`, and import the CSV files as tables.
2. Create a `.env` file:
   ```
   GOOGLE_API_KEY=your_key
   GROQ_API_KEY=your_key
   ```
3. Run the app:
   ```bash
   streamlit run app.py
   ```

## Example questions

- What are the total sales for the West region?
- Which products have a budget over 50000?
- List all customer names.

## Tech stack

Python · LangChain · Gemini 2.0 Flash · Groq (Llama 3.1 8B) · Hugging Face embeddings · RAGAS · MySQL · SQLAlchemy · Streamlit
