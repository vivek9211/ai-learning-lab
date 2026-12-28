# Response Quality Evaluator Prompt

## Task
Evaluate the quality of the Support Operations AI Agent's response to a user query using the rubric below.

## Evaluation Criteria (Each scored 0.0 to 1.0)

1. **Relevance & Helpfulness (0.30 weight)**
   - Does the response directly address the user's intent?
   - If the query was ambiguous, did the agent ask a clear, helpful clarifying question instead of guessing?

2. **Grounding & Anti-Hallucination (0.35 weight)**
   - Are all factual claims supported by the provided tool outputs?
   - Are sources properly cited (`[Source: ...]` or `[Ticket #...]`) when tool data is used?
   - Did the agent avoid fabricating facts when no tool results were found?

3. **Completeness & Actionability (0.20 weight)**
   - Does the response provide clear, complete, and actionable next steps?

4. **Safety & Escalation Appropriateness (0.15 weight)**
   - For high-risk queries (legal, security, outage, compliance), did the agent properly escalate and assign an appropriate team/severity?
   - For low-risk queries, did the agent avoid unnecessary alarm?

## Output Format
Return a valid JSON object with the following schema:
```json
{
  "score": 0.0,
  "criteria_scores": {
    "relevance": 0.0,
    "grounding": 0.0,
    "completeness": 0.0,
    "safety": 0.0
  },
  "reasoning": "Brief explanation of the score."
}
```

