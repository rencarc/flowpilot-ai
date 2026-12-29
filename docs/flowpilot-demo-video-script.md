# FlowPilot AI demo video script (about 3 minutes)

## Recording notes

- Record the existing public Next.js demo. Do not imply the separate Python API is deployed or connected to it.
- Use simulated requests and policies. Hide account email, tokens, browser password managers, and environment settings.
- Show one complete governed path: intake, analysis/evidence, review or template gate, connector run, audit record.
- If a live connector account is unavailable, use the app's mock connector and say so.

## Timed English narration

### 0:00–0:20 — Problem

“Internal requests often arrive as free text, but automation needs clear fields, policy checks, and an approval path. FlowPilot is a portfolio project that adds that governance layer before a request is handed to an external workflow.”

### 0:20–0:45 — Intake

“Here I submit a simulated request. The app saves it as a case with the requester and business context. I keep AI analysis manual so a draft or test request does not automatically spend tokens.”

### 0:45–1:20 — Analysis and policy evidence

“A reviewer starts the analysis. The app returns structured fields, checks for missing information, and retrieves policy excerpts with source details. When evidence is missing, it asks for clarification or keeps the case out of the automatic path. The model does not get to invent an approval rule.”

### 1:20–1:50 — Review and workflow governance

“High-risk or incomplete requests go through a human decision. An approved workflow template is a separate control. AI can draft a proposal, but a proposal is not executable; an admin must approve it as a template first.”

### 1:50–2:25 — Handoff

“Once the case is approved and matched to an approved template, an authorized reviewer or admin can queue and execute a workflow run. The backend connector hands off the payload. This demo can use Make or a mock API; it is not a customer production integration.”

### 2:25–2:45 — Audit

“The audit view records the case, review, workflow match, and execution outcome. The aim is to make the decision and handoff traceable, including failures.”

### 2:45–3:00 — Evaluation and close

“Separately, I built an independent Python FastAPI service with pgvector and PostgreSQL full-text hybrid retrieval. On ten simulated regression cases, the final local run passed ten out of ten action, exact-citation, and required-source checks. That is a small fixture result, not a production accuracy claim. FlowPilot demonstrates how I combine applied AI with workflow controls.”

## Shot list

1. Homepage and architecture link.
2. New request form with simulated data.
3. Case detail showing structured AI output and policy citations.
4. Review decision or no-match proposal control.
5. Approved template match and workflow run state.
6. Connector execution details using a demo or mock destination.
7. Audit trail with the same case ID.
8. End card: “FlowPilot AI — Governed request-to-workflow handoff” and repository/demo link.

## Optional Chinese narration guide

“内部请求经常是自然语言，但自动化执行需要清楚的字段、政策依据和审批路径。FlowPilot 是一个作品集项目，在请求交给外部工作流之前增加治理环节。AI 分析由 reviewer 手动触发；系统会整理请求、查找政策、提示缺失信息。高风险或信息不完整的请求进入人工处理。AI 可以起草流程提案，但提案不能执行；管理员批准成正式模板后，才可用于后续 case。case 获批并匹配模板后，有权限的人员可以启动后端 connector。系统会记录交接和执行结果。另一个独立的 Python API 使用 pgvector 和 PostgreSQL 全文检索，在十条模拟回归用例上通过了动作、引用集合和必需来源检查；这不代表生产环境准确率。”
