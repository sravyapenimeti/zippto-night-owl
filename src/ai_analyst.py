import os
import pandas as pd
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

def answer_from_data(question, tables):
    """
    Ask-the-data interface. If OPENAI_API_KEY and OPENAI_MODEL are configured,
    the model explains only the supplied computed tables. It is not allowed to
    invent metrics or execute generated SQL. Otherwise use a deterministic fallback.
    """
    context_parts=[]
    for name, table in tables.items():
        if isinstance(table,pd.DataFrame):
            context_parts.append(f"{name}:\n{table.to_string(index=False)}")
    context="\n\n".join(context_parts)
    api_key=os.getenv("OPENAI_API_KEY")
    model=os.getenv("OPENAI_MODEL")
    if api_key and model:
        try:
            from openai import OpenAI
            client=OpenAI(api_key=api_key)
            response=client.responses.create(
                model=model,
                instructions=(
                    "You are Zippto's data analyst. Answer only from the supplied computed tables. "
                    "Do not invent figures or claim causal effects beyond the randomized experiment. "
                    "State when a metric is unavailable. Mention that orderer rate is only a conversion proxy "
                    "because session/impression data is absent."
                ),
                input=f"Computed data:\n{context}\n\nQuestion: {question}"
            )
            return response.output_text
        except Exception as exc:
            return f"LLM request failed; using the local data-only fallback. Detail: {exc}\n\n{_fallback(question,tables)}"
    return _fallback(question,tables)

def _fallback(question,tables):
    q=question.lower()
    if ("day" in q or "during the day" in q) and "day_behavior" in tables:
        return tables["day_behavior"].to_string(index=False)
    if "margin" in q and "city" in q and "city_margin" in tables:
        return tables["city_margin"].to_string(index=False)
    if "experiment" in q or "free delivery" in q:
        return tables["experiment"].to_string(index=False)
    if "refund" in q and "answers" in tables:
        return tables["answers"].loc[tables["answers"].question.eq(9)].to_string(index=False)
    if "night" in q and "repeat" in q and "answers" in tables:
        return tables["answers"].loc[tables["answers"].question.eq(8)].to_string(index=False)
    return ("I can answer questions about the calculated KPI tables (margin, experiment, refunds, repeat rate and daytime behavior). "
            "Try asking: 'Do night users order more during the day?' or 'Which city has the worst night margin?'")
