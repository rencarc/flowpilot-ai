# FlowPilot AI Interview Preparation (Chinese and English)

This is a spoken interview guide. Keep the wording conversational and adjust the length to the interviewer.

## 1. Problem / Background

### 中文

我做 FlowPilot AI，是因为很多公司内部请求一开始都比较模糊。比如有人申请 payroll 系统的管理员权限，或者要更改供应商的银行信息。普通工单可以把请求存下来，但还需要有人判断信息够不够、要参考什么政策、应该走哪个审批和后续流程。

FlowPilot AI 是一个 portfolio project，用来演示怎样在自动化执行前，把这些请求整理好、检查风险和政策依据，再交给合适的人或已批准的流程。

### English

I built FlowPilot AI because internal requests often start out unclear. For example, someone may ask for admin access to a payroll system or request a change to a vendor's bank details. A normal ticket can store the request, but someone still needs to check whether the information is complete, which policy applies, and what approval and workflow are needed.

FlowPilot AI is a portfolio project. It shows how to structure these requests, check risk and policy evidence, and route them before automation runs.

## 2. My Responsibilities

### 中文

我独立设计并实现了这个全栈项目，包括 case 提交和管理、AI 分析、政策检索、人工审核、workflow template 管理、权限控制、审计记录和后端 connector。

我也实现了执行记录和失败处理。比如 workflow run 会保存状态和执行尝试，失败时记录响应和错误信息，并提供重试或取消操作。

### English

I designed and built this full-stack project. I worked on case intake and management, AI analysis, policy retrieval, human review, workflow templates, access control, audit logs, and backend connectors.

I also added execution tracking and failure handling. A workflow run stores its status and execution attempts. If it fails, the app records the response and error details and provides retry or cancel actions.

## 3. Technical Stack

### 中文

前端用 Next.js 和 TypeScript。用户、角色和业务数据用 Supabase Auth、PostgreSQL 和 RLS 管理。AI 分析和 embedding 用 OpenAI API，政策向量检索用 pgvector。外部交接通过后端 connector 完成，包括 Make webhook、自定义 webhook 和 mock API。

### English

The frontend uses Next.js and TypeScript. Supabase Auth, PostgreSQL, and RLS handle users, roles, and data access. The app uses the OpenAI API for case analysis and embeddings, and pgvector for policy search. Backend connectors handle external handoffs, including Make webhooks, custom webhooks, and a mock API.

## 4. Difficult Parts / Decisions

### 中文

最重要的设计决定，是把 AI 分析和外部执行分开。AI 可以整理请求、给出风险分类、找政策依据和推荐模板，但不能自己批准高风险请求，也不能直接调用外部系统。

为了控制成本，用户提交 case 时不会自动调用 OpenAI。reviewer 或 admin 需要手动触发分析。低风险 case 只有在找到政策依据、没有缺失信息，而且匹配到已批准模板时，才会自动批准并匹配模板。之后仍需要有权限的 reviewer 或 admin 排队并执行 connector run。

另一个难点是让流程可追踪。系统会记录谁提交了请求、AI 输出了什么、谁做了审核，以及 connector 执行结果。这样出错时可以回看在哪一步出了问题。

### English

The main design decision was to separate AI analysis from external execution. AI can structure a request, suggest a risk level, find policy evidence, and recommend a template. It cannot approve high-risk requests or call an external system by itself.

To control cost, submitting a case does not call OpenAI automatically. A reviewer or admin starts the analysis. A low-risk case is auto-approved and matched only when policy evidence is found, no required information is missing, and an approved template matches. A reviewer or admin still needs to queue and execute the connector run.

Another challenge was traceability. The app records who submitted the request, what the AI returned, who reviewed it, and what happened during connector execution. This helps identify where a failure occurred.

## 5. 30-Second Interview Version

### 中文

FlowPilot AI 是我做的一个内部请求治理和工作流交接平台。员工可以提交自然语言请求，reviewer 或 admin 触发 AI 分析后，系统会整理请求、检查缺失信息、检索相关政策并给出风险和流程建议。高风险或信息不完整的请求需要人工处理；满足条件的低风险请求可以自动批准并匹配已批准模板。之后由有权限的人触发后端 connector。项目重点是让自动化有政策依据、有审核边界，也能追踪执行结果。

### English

FlowPilot AI is a project I built for governing internal requests and handing them off to workflows. A reviewer or admin starts the AI analysis. The app structures the request, checks for missing information, retrieves relevant policies, and suggests a risk level and workflow. High-risk or incomplete cases need human review. Eligible low-risk cases can be approved and matched to an approved template. An authorized user then starts the backend connector. The goal is to make the process policy-aware, controlled, and traceable.

## 6. Two-Minute Interview Version

### 中文

举个例子，员工提交了一个 payroll 管理员权限申请。系统先保存成 case。为了控制模型成本，case 创建时不会自动调用 AI；reviewer 或 admin 需要触发分析。

分析过程中，系统会用 OpenAI 生成结构化结果，例如摘要、case 类型、风险等级和缺失信息。同时，系统会根据 case 内容搜索政策片段，并把找到的政策引用附在结果里。如果语义检索没有结果或失败，会回退到关键词检索。如果没有找到政策依据，case 不会走自动批准。

接下来系统根据风险、缺失信息和已批准模板匹配结果决定下一步。高风险、信息不完整或没有模板匹配的 case 需要进一步处理。低风险 case 只有在有政策证据、没有缺失信息并匹配到已批准模板时，才会自动批准并匹配模板。没有已批准模板时，可以创建一个 AI workflow proposal，但它只是草稿，需要 admin 审核并转换成正式模板。

审批和模板条件满足后，有权限的 reviewer 或 admin 可以创建 workflow run，再通过后端 connector 交接给 Make、custom webhook 或 mock API。系统会记录 run 状态、执行尝试、响应、延迟和失败原因，并把关键操作写入 audit log。Make 到 Google Sheets 或 Discord 是我的外部集成演示，不是产品本身的目标。

### English

Here is one example. An employee submits a request for payroll admin access. The app saves it as a case. To control model cost, creating the case does not call AI. A reviewer or admin starts the analysis.

OpenAI returns structured information, such as a summary, case type, risk level, and missing information. The app also searches policy chunks based on the case and attaches any matching citations. If semantic search returns no results or fails, the app falls back to keyword search. If no policy evidence is found, the case cannot use the low-risk auto-approval path.

The next step depends on risk, missing information, and whether an approved template matches. High-risk or incomplete cases need more review. A low-risk case is auto-approved and matched only when policy evidence exists, no required information is missing, and an approved template matches. If no approved template exists, the app can create an AI workflow proposal. It is only a draft. An admin must review it and convert it into an approved template.

After approval and template matching, a reviewer or admin can create a workflow run. A backend connector then hands it off to Make, a custom webhook, or a mock API. The app records run status, execution attempts, responses, latency, and failure reasons. Important actions are also written to the audit log. The Make integration with Google Sheets or Discord is an external handoff demo, not the product goal itself.

## 7. STAR Version

### 中文

**Situation：** 公司内部请求经常用自然语言提交，信息可能不完整，也不一定清楚要遵守什么政策或审批流程。

**Task：** 我想做一个系统，把请求整理成结构化 case，并在外部自动化执行前加入政策检查、风险处理和审核控制。

**Action：** 我用 Next.js、TypeScript 和 Supabase 做了 case 流程；接入 OpenAI 结构化分析、pgvector 政策检索和关键词回退；加入 reviewer/admin 权限、RLS、workflow templates、proposal 审核、connector handoff 和审计记录。高风险和不完整 case 需要人工处理；符合条件的低风险 case 可以自动批准并匹配模板。

**Result：** 我完成了一个端到端 portfolio demo，能从 case 提交和分析走到审核、模板匹配、外部 connector handoff 和执行记录。我没有生产规模或准确率数据，所以不会把它说成已经在真实业务中验证过的系统。

### English

**Situation:** Internal requests often arrive in natural language. They may be incomplete, and the right policy or approval path may not be clear.

**Task:** I wanted to build a system that structures these requests and adds policy checks, risk handling, and review before an external workflow runs.

**Action:** I built the case flow with Next.js, TypeScript, and Supabase. I added structured OpenAI analysis, policy search with pgvector and keyword fallback, reviewer and admin roles, RLS, workflow templates, proposal review, connector handoff, and audit logs. High-risk or incomplete cases need human handling. Eligible low-risk cases can be auto-approved and matched to a template.

**Result:** I completed an end-to-end portfolio demo. It covers case intake, analysis, review, template matching, external connector handoff, and execution tracking. I do not have production-scale or model-accuracy results, so I do not present it as a system validated in a live business environment.

## 8. One Case Walkthrough

### 中文

以 payroll 管理员权限申请为例：员工创建 case；reviewer/admin 手动启动 AI 分析；系统生成结构化结果并检索政策引用；如果缺少 manager approval 或到期时间，case 会进入需要补充信息或人工审核的路径；如果风险高，就不能走低风险自动批准；如果有匹配的已批准模板，审核后可以创建 workflow run；有权限的人执行 connector；系统保存执行结果和审计事件。

这里要注意，低风险自动批准不会自动执行 connector。创建和执行 run 是后续的受权限控制操作。

### English

Here is a payroll admin access request. The employee creates a case. A reviewer or admin starts the AI analysis. The app creates structured output and retrieves policy citations. If manager approval or an expiration date is missing, the case needs more information or human review. A high-risk case cannot use the low-risk auto-approval path. If an approved template matches, an authorized reviewer or admin can create a workflow run and execute the connector. The app saves the execution result and audit events.

One important point: low-risk auto-approval does not execute the connector. Creating and executing a run is a separate, permission-controlled step.

## 9. Common Deep-Dive Questions

### 9.1 How does risk classification work?

**中文：** OpenAI 根据 case 内容生成风险等级和结构化分析，应用会验证返回格式，并强制 high-risk 需要人工审核。自动批准还有额外门槛：必须有政策证据、没有缺失信息，而且能匹配已批准模板。当前我没有正式的风险分类准确率或独立评估集，所以我把它描述为受规则约束的 AI 分类，不会声称它已经被证明准确。

**English:** OpenAI returns a risk level and structured analysis from the case content. The app validates the response and forces high-risk cases into human review. Auto-approval has extra checks: policy evidence must exist, no required information can be missing, and an approved template must match. I do not have a formal accuracy score or a separate evaluation set yet, so I describe this as AI classification with application-level controls, not as a proven risk model.

### 9.2 What happens if RAG finds nothing useful?

**中文：** 系统先尝试 pgvector 语义检索。如果没有达到当前相似度筛选条件，或者语义检索失败，就回退到关键词检索。如果最终没有 citation，case 会标记为缺少政策证据，不能走低风险自动批准。之后需要人工检查或补充政策资料。

**English:** The app first tries semantic search with pgvector. If it finds no result above the current similarity filter, or if semantic search fails, it falls back to keyword search. If there is still no citation, the case is marked as missing policy evidence and cannot use the low-risk auto-approval path. A person can then review it or add policy information.

### 9.3 What do Auth, RBAC, and RLS each do?

**中文：** Supabase Auth 负责确认用户身份。RBAC 根据 requester、reviewer、admin 角色限制能做什么。RLS 在 PostgreSQL 数据库层限制用户能读写哪些行。关键操作也会在 server action 再检查角色，不能只依靠前端隐藏按钮。

**English:** Supabase Auth identifies the user. RBAC limits actions based on roles such as requester, reviewer, and admin. RLS controls which database rows a user can read or change. Server actions also check roles for important operations, so the system does not rely only on hiding buttons in the frontend.

### 9.4 What happens when a connector fails?

**中文：** 系统把 connector 调用记成 execution attempt，并保存状态、HTTP 响应、延迟和错误信息。失败的 run 可以按系统限制重试；排队中或运行中的 run 可以取消。项目也有 mock connector 的失败路径，方便演示错误记录和恢复操作。它目前是 portfolio demo，不代表有企业级队列或 SLA。

**English:** The app records a connector call as an execution attempt, including its status, HTTP response, latency, and error details. A failed run can be retried within the app's limits. A queued or running run can be cancelled. There is also a mock failure path to demonstrate error tracking and recovery. This is a portfolio demo; it does not claim to provide an enterprise queue or SLA.

### 9.5 What is the workflow proposal for?

**中文：** 如果 case 没有匹配到已批准模板，reviewer/admin 可以基于 case 创建 proposal。proposal 不能执行；admin 检查并转换成已批准模板后，后续 case 才能使用它。这不是让 AI 自动创建并执行新流程。

**English:** If no approved template matches a case, a reviewer or admin can create a proposal from that case. The proposal cannot run. An admin must review and convert it into an approved template before future cases can use it. AI does not create and execute a new workflow by itself.

### 9.6 How would you evaluate the AI?

**中文：** 目前我没有正式的离线评估集或准确率数字。下一步我会先整理经过人工标注的 case 样例，分别评估风险分类、缺失信息检测、检索相关性和 citation 正确性。也会跟踪 reviewer 修改或覆盖 AI 结果的比例，再用这些失败案例改进 prompt、规则和检索。

**English:** I do not have a formal offline evaluation set or accuracy numbers yet. My next step would be to create a human-labeled set of cases. I would evaluate risk classification, missing-information detection, retrieval relevance, and citation accuracy separately. I would also track how often reviewers change or override the AI result, then use those cases to improve the prompts, rules, and retrieval.

### 9.7 Why use FlowPilot instead of Make or Power Automate alone?

**中文：** Make 和 Power Automate 很适合执行已经定义好的流程。FlowPilot 处理的是执行前的请求理解和治理：请求是否完整、有没有政策依据、是否需要人工审批、能否匹配已批准模板。然后它再把获批的 handoff 交给外部执行工具。

**English:** Make and Power Automate are good at running workflows that are already defined. FlowPilot handles the intake and governance before execution. It checks whether a request is complete, whether policy evidence exists, whether human review is needed, and whether an approved template matches. It can then hand the approved request to an external automation tool.

## 10. Tradeoffs and Limitations

### 中文

- 我用手动触发 AI 分析控制 API 成本，也避免每个草稿或测试请求都消耗模型调用。
- 我用 pgvector 是为了在 Supabase/PostgreSQL 里完成语义检索，减少额外基础设施；关键词检索作为回退。
- 当前优先完成端到端治理流程和失败路径，没有正式的模型评估结果、生产流量数据或业务节省指标。
- Make/Google Sheets/Discord 是演示用外部集成。Jira、ServiceNow、Power Automate OAuth 和企业密钥库等不能说成已经完成的生产连接。
- 下一步我会建立标注评估集，改进检索和分类评估，完善 connector 超时与重复请求处理，并再接一个真实业务系统做用户验证。

### English

- I made AI analysis manual to control API cost and avoid spending tokens on every draft or test request.
- I used pgvector to run semantic search in the existing Supabase and PostgreSQL stack. Keyword search is the fallback.
- The current focus is the end-to-end governance flow and failure paths. I do not have formal model evaluation, production traffic data, or measured business savings yet.
- Make, Google Sheets, and Discord are demo integrations. I would not claim that production integrations for Jira, ServiceNow, Power Automate OAuth, or an enterprise secrets vault are complete.
- Next, I would build a labeled evaluation set, improve retrieval and classification evaluation, strengthen connector timeout and duplicate-request handling, and validate the workflow with users of a real business system.

## 11. Closing

### 中文

这个项目让我把 AI 分析、政策检索、权限、人工审核和外部自动化放进同一条可追踪流程里。它目前是 portfolio demo，但它展示了我如何把 AI 放进真实业务流程时，考虑权限、失败和人工控制。

### English

This project let me connect AI analysis, policy retrieval, access control, human review, and external automation in one traceable flow. It is a portfolio demo, but it shows how I think about permissions, failures, and human control when adding AI to a business process.
