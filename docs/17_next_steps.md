The docs, your ideas, and where BOB is today line up on one point: you’re past “can we build it?” and into “what wins the room in the next hours?” Below is a realistic priority stack for a hackathon win.

Where you are (vs docs)
Area	Doc expectation	Today
ADK Pattern A
M4
Done (Pods + tools)
Slack channel
Next in 15/16
Done (DM, dedup, BOB voice)
Task completion (Sara → done)
M5
Implemented; worth re-verifying in demo
MongoDB MCP
Judging requirement
Fixed (thread-isolated MCP + read/write paths) — see `18-mongodb-track-checklist.md`
Cloud Run
Required for hosted URL
Script exists; deploy likely not done
Demo video + Devpost
Hard requirement
Open (08-submission-checklist.md)
Live routing graph
Not in original plan
Strong differentiator — use in video
Web auth (W1–W3)
Planned
Still demo user picker
Pattern B (A2A)
Post-hackathon
Explicitly out of scope in 14
Startup notes (startup-strategy-notes.md) say: passive capture, Context API, slim pods — all post-hackathon. For the contest, check-ins + visible extraction + Slack is the right story.

What judges actually need to see
From 03-hackathon-guide.md and 08-submission-checklist.md:

Live hosted URL (Cloud Run)
≤3 min video — Ahmad update → Maria Q&A → Sara completion → suggested action → worker scan
Gemini + ADK called out in README and video
MongoDB MCP — at least one visible successful tool call (terminal/log clip is enough)
Multi-step agent — not just chat
The Live tab and Architecture tab are not submission requirements, but they’re excellent 20–30 second “wow” moments in the video.

Your ideas — honest take
1. Unknown Slack users → auto-add
Do this. High value, ~2–4 hours, very demoable.

Today unknown users get “ask admin to link you.” For the hackathon:

On first Slack DM: users.info → create users row with slack_user_id, name, default role
BOB welcomes them and they can immediately send an update
Demo line: “Anyone on Slack can talk to BOB — no IT setup.”
Skip full HR onboarding; a minimal auto-provision is enough.

2. Pod → external tools (Google Calendar, Slack apps)
Don’t build real Calendar OAuth before submission.
Do one of these (pick one, ~2–3 hours):

Option	Effort	Demo value
Stub tool schedule_focus_block (writes to agent_memories, returns fake calendar confirmation)
Low
Shows extensibility; say “Calendar MCP next” in voiceover
Slack chat.postMessage tool (post summary to a demo channel)
Low–medium
Reuses existing token; very believable
Real Google Calendar API
High (OAuth, scopes)
Skip for hackathon
Slack’s app marketplace isn’t something you integrate in a day — your bot + one tool is the story.

3. Company Brain → external tools
Logical tools (for vision / README):

Tool	Hackathon?	Why
MongoDB (direct + MCP)
Yes — core
MongoDB track
Slack channel history (search recent messages)
Maybe if time
You already have Slack; “brain reads #engineering” is compelling
GitHub / Jira / Linear
No
New OAuth + APIs
Google Drive / Calendar
No
Heavy; README “what’s next”
Highest ROI for Brain: fix or stage one clean MCP find on blockers for the video (11-pod-agent-review.md §1). That’s worth more than a second external integration.

4. Deployment
P0 — non-negotiable.
Cloud Run for API + frontend (or API on Cloud Run, frontend on Vercel). Without this you risk disqualification on “hosted project URL.”

5. Pattern B (A2A / separate deployed Pods)
Do not implement. 14 and 13 already say Pattern A for hackathon, Pattern B for production.
Do: one architecture slide / 10 seconds in video: “Today: per-user ADK instances; production: A2A peers on Agent Runtime.”

Recommended order (time-boxed)
Tier 0 — Submission blockers (do first)
#	Task	Why
1
Deploy to Cloud Run
Hosted URL
2
End-to-end smoke test on hosted URL (08 §6)
Ahmad → Sara → Maria → monitor
3
Record 3-min video per 08 §4
Hard requirement
4
README per 08 §3 (ADK, MCP, Cloud Run, diagram)
Judging
5
One MCP success moment in video (fix env or record locally)
MongoDB track
Tier 1 — High impact, easy (if you have 4–8 hours before video)
#	Task	Demo moment
6
Slack auto-provision unknown users
New person DMs BOB → works instantly
7
Video: Slack + Live tab
Message in Slack → Live tab steps animate
8
Re-verify Sara “finished login”
Blocker resolves, task done
9
Architecture tab in video (10s)
“Here’s the full agentic stack”
Tier 2 — Only if Tier 0–1 are done
#	Task	Notes
10
Stub pod tool (schedule_focus_block or notify_slack_channel)
“External tools” story without OAuth
11
Brain reads a seeded “calendar conflict” from MongoDB
Fake calendar via data, not API
12
USE_MCP=false in prod + honest README if MCP still flaky
Better than broken activity feed in demo
Tier 3 — Ignore until after hackathon
Pattern B / Agent Runtime / A2A implementation
Real Google Calendar / GitHub connectors
NextAuth + role-based web (demo picker is fine for judges)
Teams, email, mobile channels
Passive capture / connector pipeline (startup-strategy-notes.md)
Second agent framework (CrewAI/LangGraph)
Polishing dashboard beyond demo script
More channel dedup edge cases (you fixed the main ones)
Suggested demo script (updated for what you built)
Time	Scene
0:00–0:20
Problem slide
0:20–0:45
Architecture tab — People → Slack/Web → BOB → Brain → MongoDB
0:45–1:10
Ahmad update (web or Slack) → extraction on dashboard
1:10–1:25
Live tab — same message, steps appear in real time
1:25–1:45
Maria: “What’s blocking login?” → grounded answer
1:45–2:05
Sara: “I finished the login screen” → task done, blocker resolved
2:05–2:20
MCP tool-call flash (terminal) or activity feed
2:20–2:35
Blocker monitor scan
2:35–2:50
Optional: new Slack user auto-provisioned → instant reply
2:50–3:00
Vision slide: Context API, Pattern B, more connectors
Win strategy (one paragraph)
Judges score functional agent + Gemini/ADK + MCP + real-world problem. You already have the agent loop, Slack, and a live observability story most teams won’t. Don’t spread time on Pattern B or Calendar OAuth. Ship deploy + video + README, add Slack auto-provision and one MCP moment, and use Architecture + Live tabs in the video as your technical differentiator.

If you want to pick one feature to implement next in code, Slack auto-provision is the best balance of your list: easy, demoable, and directly supports the “company brain that grows as people join” narrative. I can implement that next if you’d like.