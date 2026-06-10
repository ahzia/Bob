# BOB — Business Operations Brain

## A Slack-Native Company Brain Powered by Gemini, Google Cloud, and MongoDB

### One-Line Pitch

BOB is a company AI operating system that turns daily work updates into a living company brain, helping teams understand what is happening, what is blocked, and what needs action.

---

# Product Overview

BOB — Business Operations Brain — is an AI-powered company context layer built for the Google Cloud Rapid Agent Hackathon.

The long-term vision is to create a full Company AI Operating System: every employee has a personal work agent, and all personal agents are connected to a central Company Brain. These agents help employees manage tasks, avoid forgotten commitments, report blockers, and capture decisions. The Company Brain receives structured, permissioned work signals from these agents and turns them into a living map of the organization.

For this hackathon, we are building a focused MVP: a Slack-first AI agent that collects daily updates from employees, extracts tasks, blockers, decisions, dependencies, and project status, stores them in MongoDB as structured company memory, and allows managers to ask the Company Brain what is happening across the team.

BOB is not just a chatbot over documents. It is a first step toward a real-time company context provider for AI agents.

---

# The Problem

The biggest blocker to AI automation inside companies is not only model quality. It is company context.

Modern companies run on scattered knowledge. Important information lives in Slack messages, old email threads, meetings, Jira tickets, GitHub issues, Notion pages, Google Drive files, support tickets, dashboards, and people’s heads.

Humans can often work in this messy environment because they remember who to ask, where to look, and how things are actually done. AI agents cannot reliably operate like that.

This creates several problems:

1. **Managers do not know what is happening in real time**
   They must ask people manually for updates, blockers, and project status.

2. **Employees repeat the same status updates**
   Daily standups, check-ins, and follow-up messages consume time without creating structured memory.

3. **Blockers are discovered too late**
   A task may be blocked for days before the right person notices.

4. **Company knowledge becomes stale**
   Decisions happen in conversations, but they are not captured in the official knowledge base.

5. **AI agents lack operational context**
   They may know general information, but not how a specific company works, who owns what, what is blocked, what rules apply, or what changed recently.

The result: companies want AI automation, but their internal knowledge is too fragmented and unstructured for AI agents to use safely.

---

# Our Solution

BOB creates a living company brain from the flow of daily work.

Every employee interacts with BOB through Slack. BOB asks for daily updates, captures tasks, blockers, decisions, and dependencies, and stores this information as structured company memory.

Managers can then ask BOB questions such as:

* What is blocked today?
* Which project is at risk?
* What is Ahmad working on?
* What changed since yesterday?
* Who should I follow up with?
* Which tasks depend on another person?
* What decisions were made this week?

BOB uses Gemini to reason over the current state of the company and MongoDB as the persistent memory layer for storing and retrieving structured company context.

---

# Future Vision: Full Product

The future version of BOB is a Company AI Operating System made of three layers:

## 1. Personal Agent Pods

Every employee gets a personal AI work companion.

This personal agent helps the employee:

* plan the day
* remember tasks
* avoid last-minute delays
* prepare standup updates
* track blockers
* summarize progress
* follow up on commitments
* manage deadlines
* interact with company knowledge
* share structured updates with the Company Brain

Each personal agent has its own memory, tools, and permissions.

The memory system can include:

* temporary memory
* permanent memory
* private memory
* shared work memory

The personal agent works for the employee first. It should not expose private context to the company. It only shares structured, permissioned, work-relevant information with the Company Brain.

---

## 2. Central Company Brain

The Company Brain is the central AI context layer of the organization.

It receives structured signals from personal agents and connected tools, then builds a living company graph.

The graph can include:

* people, teams, roles, and responsibilities
* customers, accounts, vendors, and partners
* products, services, features, and systems
* projects, tasks, milestones, and deadlines
* policies, procedures, rules, and exceptions
* decisions, rationales, and historical context
* workflows, approvals, and escalation paths
* blockers, risks, dependencies, and ownership
* metrics, definitions, dashboards, and data lineage
* tools, APIs, permissions, and access rules

The Company Brain becomes the AI-readable operating model of the company.

It can answer company-level questions, coordinate agents, identify missing context, and provide safe context to other AI tools before they act.

---

## 3. Worker Agents

Worker agents are specialized sub-agents controlled by the Company Brain.

Examples:

* **Blocker Monitor**
  Finds unresolved blockers and notifies the right people.

* **Deadline Monitor**
  Checks whether projects or customer deadlines are at risk.

* **Decision Capture Agent**
  Extracts important decisions and adds them to company memory.

* **Documentation Freshness Agent**
  Detects outdated or conflicting internal knowledge.

* **Customer Risk Agent**
  Monitors customer-related updates and identifies risks.

* **Approval Flow Agent**
  Checks whether a workflow requires approval and whether the correct person is involved.

These worker agents use the Company Brain graph as their source of truth and report back when action is needed.

---

# Hackathon MVP: What We Are Building Now

For the hackathon, we are building a focused version of BOB that proves the core concept.

## Current Version

The current version is a Slack-native Company Brain MVP.

It includes:

1. **Slack Bot Interface**
   Employees interact with BOB through Slack.

2. **Daily Check-Ins**
   BOB asks employees what they are working on, what is blocked, and what changed.

3. **Structured Memory Extraction**
   Gemini extracts structured information from natural language updates:

   * person
   * team
   * project
   * task
   * status
   * blocker
   * dependency
   * deadline
   * decision
   * risk level

4. **MongoDB Company Memory**
   Extracted information is stored in MongoDB as persistent company memory.

5. **Company Brain Q&A**
   Managers can ask BOB questions about team status, blockers, project risk, and dependencies.

6. **Basic Company Graph**
   BOB stores relationships between people, projects, tasks, blockers, and dependencies.

7. **Worker Agent: Blocker Monitor**
   A simple worker agent scans stored updates and identifies unresolved blockers or project risks.

8. **Suggested Actions**
   BOB can suggest follow-up messages or next steps, keeping humans in control.

---

# Example Demo Flow

## Scenario

The demo company has three people:

* Ahmad — Backend Developer
* Sara — Product Designer
* Maria — Engineering Manager

They are working on the Login Project.

---

## Step 1: Daily Update

BOB asks Ahmad in Slack:

“Good morning Ahmad. What are you working on today? Any blockers?”

Ahmad replies:

“I’m working on the login API. I’m blocked because I need the final design specs from Sara.”

BOB extracts:

* Person: Ahmad
* Role: Backend Developer
* Project: Login Project
* Task: Login API
* Status: In Progress
* Blocker: Waiting for final design specs
* Dependency: Sara
* Risk: Backend may be delayed if design specs are late

This is stored in MongoDB.

---

## Step 2: Another Team Update

BOB asks Sara:

“What are you working on today?”

Sara replies:

“I’m finishing the login screens. I should have the final specs ready by 3 PM.”

BOB extracts:

* Person: Sara
* Role: Product Designer
* Project: Login Project
* Task: Login Screens
* Status: In Progress
* Expected Completion: 3 PM
* Related Dependency: Ahmad’s login API

This is also stored in MongoDB.

---

## Step 3: Manager Asks the Company Brain

Maria asks BOB:

“What is blocking the login project?”

BOB checks the stored company memory and replies:

“The login project is currently blocked because Ahmad needs final design specs from Sara before completing the login API. Sara expects to finish the specs by 3 PM. Current risk is moderate. If the specs are delayed beyond today, backend implementation may slip by one day.”

---

## Step 4: Suggested Action

Maria asks:

“What should I do next?”

BOB replies:

“Suggested action: ask Sara to confirm whether the final specs will still be ready by 3 PM, then notify Ahmad when they are available.”

BOB can generate a follow-up message:

“Sara, Ahmad is blocked on the login API and waiting for the final design specs. Can you confirm if they will be ready by 3 PM?”

The manager can approve, edit, or send the message.

---

# Why This Goes Beyond Chat

BOB is not just answering questions.

It performs a multi-step workflow:

1. Collects human updates
2. Extracts structured work context
3. Stores persistent memory
4. Connects people, tasks, projects, and blockers
5. Retrieves relevant context
6. Reasons over project risk
7. Suggests next actions
8. Keeps the human in control

This makes BOB an agentic system, not only a chatbot.

---

# Partner Track

## Selected Track: MongoDB

MongoDB is the best partner track for BOB because BOB needs a persistent company memory layer.

The core of the product is not just conversation. It is structured memory, context retrieval, and a living company graph.

MongoDB is used as the operational memory layer for:

* users
* personal agent memories
* teams
* projects
* work updates
* tasks
* blockers
* decisions
* dependencies
* company graph nodes
* company graph edges
* worker agent findings

Through MongoDB MCP, Gemini can access and update company memory as part of the agent workflow.

---

# Technology Stack

## Required Hackathon Technologies

### Google Cloud

Used for hosting, agent infrastructure, and deployment.

Potential Google Cloud services:

* Google Cloud Agent Builder
* Gemini models
* Cloud Run
* Secret Manager
* Google Cloud IAM
* Cloud Logging

### Gemini

Used as the reasoning engine for BOB.

Gemini handles:

* understanding employee updates
* extracting structured work data
* answering manager questions
* reasoning over blockers and dependencies
* generating suggested actions
* summarizing project status
* identifying risks

### Google Cloud Agent Builder

Used to create and orchestrate the agent workflow.

Agent Builder can be used for:

* defining the Company Brain agent
* connecting tools
* managing agent behavior
* grounding responses in company data
* deploying the agent interface or API

### MongoDB MCP Server

Used as the partner MCP integration.

MongoDB MCP gives the agent access to company memory.

The agent can:

* create records
* retrieve work updates
* query project context
* update blockers
* store decisions
* fetch related tasks
* read and write company graph data

---

## Application Technologies

### Frontend

Potential stack:

* Next.js
* React
* TypeScript
* Tailwind CSS

Frontend pages:

* Landing page
* Demo dashboard
* People view
* Projects view
* Blockers view
* Company Brain chat view

### Backend

Potential stack:

* Node.js
* Express or Next.js API routes
* TypeScript

Backend responsibilities:

* receive Slack events
* call Gemini / Agent Builder
* communicate with MongoDB MCP
* store structured updates
* run worker-agent logic
* return responses to Slack or the web dashboard

### Slack Integration

Slack is the first communication channel.

Slack is used for:

* employee check-ins
* standup updates
* manager questions
* bot responses
* suggested follow-ups

For the hackathon version, one Slack bot represents BOB. Internally, the backend simulates personal agent pods for each user.

### Database

MongoDB Atlas is used as the persistent memory and company graph store.

---

# System Architecture

```txt
Slack / Web Dashboard
        ↓
BOB Backend API
        ↓
Google Cloud Agent Builder + Gemini
        ↓
Agent Router
        ├── Personal Agent Simulator
        ├── Company Brain Agent
        └── Blocker Monitor Worker
        ↓
MongoDB MCP Server
        ↓
MongoDB Atlas
        ├── users
        ├── teams
        ├── projects
        ├── work_updates
        ├── tasks
        ├── blockers
        ├── decisions
        ├── dependencies
        └── company_graph
```

---

# Agent Architecture

## 1. Personal Agent Simulator

In the full product, every employee will have a dedicated personal agent.

For the hackathon MVP, we simulate personal agents in the backend.

Each simulated personal agent stores:

* user profile
* role
* team
* current tasks
* blockers
* recent updates
* shared work memory

The personal agent extracts and shares only work-relevant information with the Company Brain.

---

## 2. Company Brain Agent

The Company Brain agent is responsible for company-level reasoning.

It can:

* answer manager questions
* retrieve relevant company memory
* summarize project status
* identify blockers
* detect dependencies
* suggest actions
* ask personal agents for missing context
* update the company graph

---

## 3. Blocker Monitor Worker

The Blocker Monitor is the first worker agent.

It scans recent updates and detects:

* unresolved blockers
* blocked tasks
* dependency risks
* missing owners
* tasks close to deadlines
* projects with no recent progress

It reports findings back to the Company Brain.

---

# Data Model

## users

Stores employee information.

Fields:

* id
* name
* role
* team
* slack_user_id
* permissions
* created_at
* updated_at

---

## teams

Stores company teams.

Fields:

* id
* name
* manager_id
* description
* created_at
* updated_at

---

## projects

Stores projects.

Fields:

* id
* name
* description
* owner_id
* team_id
* status
* deadline
* risk_level
* created_at
* updated_at

---

## work_updates

Stores daily employee updates.

Fields:

* id
* user_id
* project_id
* raw_message
* extracted_summary
* date
* status
* created_at

---

## tasks

Stores tasks extracted from updates.

Fields:

* id
* title
* description
* owner_id
* project_id
* status
* deadline
* source_update_id
* created_at
* updated_at

---

## blockers

Stores blockers.

Fields:

* id
* title
* description
* blocked_user_id
* project_id
* blocking_person_id
* status
* severity
* suggested_action
* source_update_id
* created_at
* updated_at

---

## decisions

Stores decisions and rationales.

Fields:

* id
* title
* description
* decision_maker_id
* project_id
* rationale
* source_update_id
* created_at

---

## dependencies

Stores dependencies between people, tasks, and projects.

Fields:

* id
* source_type
* source_id
* target_type
* target_id
* dependency_type
* status
* created_at
* updated_at

---

## company_graph

Stores graph-style relationships.

Fields:

* id
* node_type
* node_id
* related_node_type
* related_node_id
* relationship
* confidence
* source
* created_at
* updated_at

---

# Key Agent Tools

## create_work_update

Stores a new employee update.

Input:

* user
* raw message
* date
* channel

Output:

* stored update ID

---

## extract_company_context

Uses Gemini to extract structured information from a natural language update.

Input:

* raw update text
* user context
* existing project context

Output:

* tasks
* blockers
* decisions
* dependencies
* deadlines
* risks

---

## save_structured_context

Saves extracted context into MongoDB.

Input:

* extracted structured data

Output:

* saved records

---

## query_company_memory

Retrieves relevant company context from MongoDB.

Input:

* user question
* user role
* permissions
* relevant project or team

Output:

* relevant updates, tasks, blockers, decisions, and graph relationships

---

## answer_company_question

Uses Gemini to generate a grounded answer from retrieved company memory.

Input:

* question
* retrieved memory
* user role
* permission context

Output:

* answer
* reasoning summary
* suggested actions

---

## run_blocker_monitor

Worker agent that scans stored updates for blockers and risks.

Input:

* date range
* team or project

Output:

* unresolved blockers
* risk summary
* suggested follow-ups

---

## generate_follow_up_message

Creates a suggested Slack follow-up message.

Input:

* blocker
* recipient
* project context
* manager instruction

Output:

* message draft

---

# User Roles

## Employee

Can:

* submit daily updates
* ask their personal agent about tasks
* view their own tasks and blockers
* receive reminders
* approve what gets shared

## Manager

Can:

* ask about team status
* see team blockers
* view project risks
* request summaries
* generate follow-up messages

## Company Admin

Future role.

Can:

* manage permissions
* configure tools
* set retention policies
* define company workflows
* configure worker agents

---

# Permissions and Privacy

BOB is designed to avoid becoming employee surveillance.

The personal agent works for the employee first.

The Company Brain only receives structured, permissioned, work-relevant signals.

Examples of shareable information:

* current task
* project status
* blocker
* deadline
* dependency
* decision
* risk

Examples of private information:

* personal notes
* private reminders
* sensitive personal context
* unrelated private conversations
* information outside the user’s permission level

In the hackathon version, the permission model is simplified. In the full product, permission controls, audit logs, role-based access, and user consent will be core product features.

---

# Technical Requirements

## Functional Requirements

The hackathon MVP must:

1. Allow users to submit work updates.
2. Use Gemini to extract structured work context.
3. Store structured data in MongoDB.
4. Use MongoDB MCP as the partner integration.
5. Allow a manager to ask company-level questions.
6. Retrieve relevant memory from MongoDB.
7. Use Gemini to generate grounded answers.
8. Detect blockers and project risks.
9. Suggest follow-up actions.
10. Provide a working web or Slack-based demo.

---

## Non-Functional Requirements

The system should be:

1. **Fast enough for demo usage**
   Responses should return within a few seconds when possible.

2. **Permission-aware**
   Even in MVP form, the architecture should separate private user memory from shared company memory.

3. **Expandable**
   The architecture should support future tools, channels, and worker agents.

4. **Auditable**
   Stored records should include source information and timestamps.

5. **Human-in-the-loop**
   BOB should suggest actions but should not autonomously send sensitive messages or perform risky actions without approval.

6. **Grounded in company memory**
   Answers should be based on retrieved context from MongoDB, not only model guesses.

---

# Hackathon Submission Requirements

The project submission should include:

1. **Hosted Project URL**
   A public URL where judges can test the product.

2. **Public Code Repository**
   The repository should include all necessary source code, setup instructions, and an open-source license file.

3. **Demo Video**
   A video of approximately 3 minutes showing the product working.

4. **Project Description**
   A clear explanation of:

   * the problem
   * the solution
   * features
   * technologies used
   * Google Cloud usage
   * MongoDB MCP usage
   * findings and learnings

5. **Track Selection**
   Submit under the MongoDB partner track.

---

# 24-Hour Build Plan

## Priority 1: Core Agent Flow

Build the main workflow:

1. User submits update.
2. Gemini extracts structured context.
3. Data is stored in MongoDB.
4. Manager asks a question.
5. Agent retrieves relevant memory.
6. Gemini answers with summary and suggested action.

---

## Priority 2: Demo Interface

Build one of the following:

### Option A: Slack-first Demo

Use Slack as the main interface.

Best if Slack integration works quickly.

### Option B: Web-first Demo

Build a Slack-like web demo with:

* employee update input
* manager question input
* company brain response panel
* blockers dashboard

Best if Slack setup becomes slow.

### Recommended Approach

Build the web demo first, then add Slack if time allows.

This reduces risk and ensures there is always a working hosted project.

---

## Priority 3: Visual Dashboard

Add a simple dashboard showing:

* active projects
* team members
* latest updates
* blockers
* risks
* suggested follow-ups

This improves the product design and makes the demo easier to understand.

---

# MVP Pages

## Landing Page

Explains:

* what BOB is
* the problem
* the solution
* the demo scenario
* technology stack

## Dashboard

Shows:

* people
* projects
* blockers
* latest updates
* risk status

## Company Brain Chat

Allows a manager to ask:

* What is blocked today?
* Which project is at risk?
* What changed today?
* Who should I follow up with?

## Employee Update Page

Allows employees to submit daily updates.

---

# Demo Script

## Opening

“Companies want AI agents, but AI agents do not understand how a specific company works. Knowledge is scattered across Slack, tickets, meetings, and people’s heads. BOB solves this by turning daily work updates into a living company brain.”

## Demo Step 1

“Ahmad submits a daily update. He is working on the login API and is blocked by missing design specs from Sara.”

## Demo Step 2

“BOB uses Gemini to extract structured context from Ahmad’s message and stores it in MongoDB as company memory.”

## Demo Step 3

“Sara submits her update. She is finishing the login screens by 3 PM. BOB links Sara’s task to Ahmad’s blocker.”

## Demo Step 4

“Now Maria, the manager, asks: what is blocking the login project?”

## Demo Step 5

“BOB retrieves relevant context from MongoDB and uses Gemini to answer. It identifies the blocker, explains the dependency, estimates the risk, and suggests a follow-up action.”

## Closing

“This is the first step toward a full Company AI Operating System: personal agents for every employee, connected to one living company brain that provides trusted context to AI agents.”

---

# What We Are Not Building Yet

For the hackathon, we are not building the complete future product.

Not included in MVP:

* real separate agent for every employee
* full enterprise permissions
* full Slack workspace ingestion
* calendar integration
* GitHub/Jira integration
* CRM integration
* meeting transcript ingestion
* advanced graph visualization
* autonomous workflow execution
* enterprise admin console

These are future expansion areas.

---

# Future Roadmap

## Phase 1: Hackathon MVP

* Slack or web-based daily updates
* Gemini extraction
* MongoDB memory
* Company Brain Q&A
* blocker monitor worker
* simple dashboard

## Phase 2: Real Personal Agent Pods

* individual user memory
* private/shared memory separation
* task reminders
* personal productivity assistant
* user-controlled sharing

## Phase 3: Tool Integrations

* Google Calendar
* GitHub
* GitLab
* Jira
* Linear
* Notion
* Google Drive
* CRM
* support tools

## Phase 4: Company Context Graph

* people graph
* project graph
* workflow graph
* decision graph
* dependency graph
* policy graph

## Phase 5: Context API for AI Agents

BOB becomes a context provider for other AI agents.

Before another AI tool acts, it can ask BOB:

* What is the relevant policy?
* Who owns this workflow?
* What permissions apply?
* What previous decisions matter?
* What are the exceptions?
* Should this be escalated?

## Phase 6: Safe AI Automation

BOB eventually enables safe workflow execution:

* approval routing
* customer follow-ups
* internal status updates
* project risk alerts
* documentation updates
* support workflow guidance
* incident response assistance

---

# Why BOB Matters

AI agents are becoming powerful, but they still lack the company-specific context needed to operate safely.

BOB provides that missing layer.

It turns scattered work updates into structured company memory.
It turns daily standups into a living execution graph.
It turns fragmented knowledge into context that AI agents can use.

The future of work will not be one chatbot answering questions from documents.

The future is a company brain: a living, permissioned, continuously updated context layer that helps people and AI agents coordinate, decide, and act.

BOB is the first step toward that future.

---

# Final Product Summary

BOB is a Slack-native company brain for the hackathon and a full Company AI Operating System for the future.

Current hackathon version:

* collects team updates
* extracts tasks and blockers
* stores structured memory in MongoDB
* uses Gemini for reasoning
* answers manager questions
* suggests follow-up actions

Future product:

* personal AI agent for every employee
* central Company Brain
* worker agents
* company context graph
* tool integrations
* permissioned memory
* context API for AI agents
* safe company automation

BOB helps companies move from scattered updates to a living company brain.
