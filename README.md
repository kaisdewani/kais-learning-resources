<a id="top"></a>

<div align="center">
  <h1>🧠 kAIs Learning Resources</h1>
  <h3>Learn modern AI by building repeatable systems—not collecting random prompts.</h3>
  <p>A practical field guide to <strong>agent skills</strong>, <strong>model routing</strong>, <strong>feedback loops</strong>, and <strong>AI-native product design</strong>.</p>
  <p>
    <a href="#start-here"><img src="https://img.shields.io/badge/curated-guide-2563EB?style=for-the-badge" alt="Curated guide"></a>
    <a href="#agent-skills"><img src="https://img.shields.io/badge/agent-workflows-7C3AED?style=for-the-badge" alt="Agent workflows"></a>
    <a href="#four-week-plan"><img src="https://img.shields.io/badge/beginner-friendly-059669?style=for-the-badge" alt="Beginner friendly"></a>
    <a href="#resource-directory"><img src="https://img.shields.io/badge/living-resource-EA580C?style=for-the-badge" alt="Living resource"></a>
  </p>
  <sub>👀 Observe → 🧩 Standardize → 🧭 Route → 🔁 Loop → 📝 Document</sub>
</div>

---

> [!IMPORTANT]
> AI becomes more useful when you stop treating every interaction as a one-off prompt. Build reusable instructions, route work intentionally, and create feedback loops that improve the system over time.

<a id="start-here"></a>

## Start Here 🚀

Choose the path that matches what you want to accomplish today.

| I want to… | Start with | You will leave with… |
| --- | --- | --- |
| See the exact tools I currently use | [My AI toolset](#my-ai-toolset) | A practical end-to-end stack |
| Follow smart practitioners | [People and channels](#people-and-channels) | A focused learning feed |
| Make agents work consistently | [Agent skills](#agent-skills) | A reusable workflow |
| Turn a tutorial into a system | [Transcript to skill](#transcript-to-skill) | Your own `SKILL.md` |
| Spend model capacity wisely | [Model routing](#model-routing) | A practical routing policy |
| Improve results every cycle | [Learning loops](#learning-loops) | A bounded feedback loop |
| Keep AI-built products coherent | [`DESIGN.md`](#design-md) | A persistent design language |
| Build momentum from scratch | [Four-week plan](#four-week-plan) | Four concrete artifacts |

## What You Will Learn

- **My AI toolset:** The tools I currently use for design, coding, App Store research, and release automation
- **People to follow:** Creators who share practical AI and agent workflows
- **Agent skills:** Reusable instructions that shape how an agent handles specialized work
- **Model routing:** Choosing the right model and instruction file for each type of task
- **Learning loops:** Improving results by repeatedly observing, correcting, and rerunning
- **`DESIGN.md`:** Giving AI-built products a consistent visual language

<a id="my-ai-toolset"></a>

## My AI Toolset — As of July 19, 2026 🧰

<sub>Last updated: July 19, 2026 at 7:33 PM ET. This is a snapshot of my personal setup—not a permanent pricing guide or a claim that everyone needs the same stack.</sub>

I use a small set of tools with clearly separated responsibilities. The goal is not to make every tool do everything. I route each part of the product workflow to the tool that gives me the strongest result with the least unnecessary usage.

> [!NOTE]
> **MCP** stands for **Model Context Protocol**. An MCP server lets an AI agent query a service or resource directly instead of relying on repeated manual searching and copy-and-paste.

| Tool | My current access | How I use it | Role in the workflow |
| --- | --- | --- | --- |
| [Codex](https://openai.com/codex/) | **20× plan** | My primary coding environment for implementation, debugging, refactoring, testing, code review, and repository workflows | Turns specifications and approved designs into working software |
| [Claude](https://claude.ai/) | **$20 plan** | Mainly for design thinking, interface direction, visual critique, design prompts, and creating or refining `DESIGN.md` files | Helps define what should be built and how it should feel before implementation |
| [Mobbin MCP](https://mobbin.com/mcp) | MCP access through Mobbin | Searches real shipped product screens and flows for onboarding, paywalls, settings, navigation, permissions, and other UI patterns | Grounds design work in proven product patterns instead of generic AI layouts |
| [Astro ASO + MCP](https://tryastro.app/docs/mcp/) | Astro with its MCP integration | App Store keyword research, competitor discovery, popularity and difficulty analysis, ranking research, and metadata planning | Helps decide how an app should be positioned and discovered in the App Store |
| [App Store Connect CLI (`asc`)](https://github.com/rorkai/App-Store-Connect-CLI) | Open-source command-line tool | Automates App Store Connect work such as metadata, builds, TestFlight, screenshots, release preparation, and submission workflows | Reduces repetitive manual release work and makes App Store publishing more reproducible |

### How the tools work together

```text
Mobbin MCP → Claude → Codex → Astro MCP → App Store Connect CLI → Publish and learn
```

1. **Research design patterns with Mobbin MCP.** I look for strong examples from products that have already solved a similar user-flow problem.
2. **Shape the design with Claude.** I use those references to produce an original direction, screen requirements, design critiques, and a reusable `DESIGN.md`.
3. **Build and verify with Codex.** Codex handles the implementation, tests, debugging, reviews, repository changes, and iteration against the approved design.
4. **Research positioning with Astro MCP.** I investigate competitors, keywords, popularity, difficulty, rankings, and localization opportunities before finalizing App Store metadata.
5. **Ship with App Store Connect CLI.** I use `asc` to automate metadata and release operations rather than repeating every action manually in App Store Connect.
6. **Document what worked.** I share the workflow, failures, and improvements so the next project starts with a better system.

> [!TIP]
> **See the workflow in practice:** [Building Goli in a week: how AI workflows actually changed how I build](https://www.linkedin.com/posts/kaisdewani_ai-buildinpublic-ios-ugcPost-7449791130717614080-sskN/?utm_source=share&utm_medium=member_android&rcm=ACoAACfLdeYBZ9F1p2I3FfasSV4z-WCdwvlkvhg) — my LinkedIn write-up about using AI workflows while building an iOS app.

---

## The Learning Loop

This is not meant to be read as a glossary. Follow the sequence below and apply each idea to a small, real project. The goal is to create a repeatable personal AI workflow—not simply collect links.

| Step | Focus | What to do |
| ---: | --- | --- |
| 1 | **Observe** | Follow practitioners and note how they prompt, structure projects, review work, and recover from failures. |
| 2 | **Standardize** | Use skills and project instruction files so your agents follow repeatable workflows. |
| 3 | **Route** | Match planning, orchestration, implementation, research, and review work to the right model tier. |
| 4 | **Loop** | Run small cycles, inspect the output, fix the failure mode, and repeat. |
| 5 | **Document** | Capture design decisions, domain language, quality gates, and lessons for future sessions. |

## Table of Contents

- [My AI Toolset — Current Stack](#my-ai-toolset)

1. [People and Channels to Follow](#people-and-channels)
2. [Agent Skills: Reusable Ways of Working](#agent-skills)
3. [Turning Videos into Custom Skills](#transcript-to-skill)
4. [Model Routing and Instruction Files](#model-routing)
5. [Learning Loops and the Ralph Mindset](#learning-loops)
6. [`DESIGN.md` for Consistent Product Design](#design-md)
7. [A Four-Week Learning Plan](#four-week-plan)
8. [Reusable Prompt Templates](#prompt-templates)
9. [Resource Directory](#resource-directory)

> [!TIP]
> Keep this guide alive. After every useful resource, write one sentence answering: **What did I learn, and what will I change in my workflow?** A small annotated library is more valuable than hundreds of unreviewed bookmarks.

---

<a id="people-and-channels"></a>

## 1. People and Channels to Follow 👀

Start by watching how experienced users frame problems, choose tools, and critique model output.

### Theo — t3.gg

Developer-focused commentary and experiments around AI tools, coding workflows, model behavior, and the fast-changing software ecosystem.

[Watch Theo on YouTube](https://www.youtube.com/@t3dotgg/videos)

### Ben Davis

Hands-on content about AI-assisted development, coding agents, and practical workflows worth testing in your own projects.

[Watch Ben Davis on YouTube](https://www.youtube.com/@bmdavis419)

### Geoffrey Huntley

Writing and talks about Ralph loops, context engineering, agent orchestration, and treating AI workflows as programmable systems.

[Read Geoffrey Huntley](https://ghuntley.com/loop/)

### Learn from creators instead of passively watching

1. Choose one video or post tied to a problem you currently have.
2. Write down the workflow being demonstrated—not just the tool names.
3. Capture the prompts, files, checkpoints, and review steps that produced the result.
4. Test the workflow on a small project and note where it fails in your environment.
5. Convert the repeatable parts into a skill, project instruction, checklist, or template.

Creators often share experiments on X before publishing full videos. Browse their public posts on [X](https://x.com/). A third-party viewer such as [xcancel](https://xcancel.com/) can be useful when you only need to read public posts, but availability can change and it is not an official X service.

### Simple note-taking format

| Resource | Core idea | Try this | Keep, revise, or reject? |
| --- | --- | --- | --- |
| Video or post title | One-sentence summary | A small experiment | Did it improve quality, speed, or cost? |
| Follow-up | What failed? | Change a skill or instruction | Keep, revise, or discard |

---

<a id="agent-skills"></a>

## 2. Agent Skills: Reusable Ways of Working 🧩

Skills are one of the most useful ways to make an agent behave consistently on specialized tasks.

A **skill** is a reusable package of instructions—and sometimes scripts, examples, references, or templates—that an agent loads when a task matches. Instead of repeatedly explaining how to review a design, write tests, debug a failure, or structure a document, you teach the workflow once and reuse it.

> [!NOTE]
> A good skill tells the agent **when to activate**, **what inputs it needs**, **which steps to follow**, **how to verify quality**, and **what the final output should look like**.

### Skills vs. project instructions vs. tools

| Layer | Purpose | Example | Best for |
| --- | --- | --- | --- |
| **`CLAUDE.md` / `AGENTS.md`** | Standing rules and context for a project or workspace | Coding standards, model routing, verification rules | Instructions that should apply across many tasks |
| **Skill** | A reusable procedure for a specific type of work | Design review, TDD, debugging, transcript analysis | Repeatable domain workflows |
| **Tool, MCP, or connector** | Gives the agent an action or data source | Browser, GitHub, database, calendar, simulator | Doing work or retrieving live information |
| **Prompt** | A one-time request for the current task | “Review this screen for accessibility” | Ad hoc work that is not yet reusable |

### Recommended skill libraries

#### [Superpowers by obra](https://github.com/obra/superpowers)

A broad agentic software-development methodology built from composable skills. It emphasizes design before implementation, worktrees, plans, test-driven development, reviews, and verification.

#### [Skills for Real Engineers by Matt Pocock](https://github.com/mattpocock/skills)

A collection of small, adaptable engineering skills focused on alignment, specifications, issue workflows, debugging, testing, architecture, and practical agent use.

#### [The Agent Skills Directory](https://www.skills.sh/)

A searchable directory for discovering skills from many repositories, including engineering, design, testing, research, and productivity workflows.

#### [Matt Pocock’s skills workflow tutorial](https://www.youtube.com/watch?v=M6mYodf0dJM)

A walkthrough of the end-to-end workflow for installing, setting up, and using the skills repository.

### What to look for before adopting a skill

- **Clear trigger:** The description makes it obvious when the skill should activate.
- **Specific workflow:** The steps are concrete enough that two sessions produce similar behavior.
- **Quality gates:** The skill requires tests, screenshots, citations, validation, or another form of evidence.
- **Boundaries:** It explains what it should not do and when to ask for input.
- **Portability:** Project-specific assumptions are easy to identify and change.
- **Safe execution:** You understand any scripts, permissions, network access, or file changes it may perform.

> [!WARNING]
> A skill can contain powerful instructions or executable scripts. Read the source, understand the permissions, test it in a disposable project, and never expose secrets simply because a repository is popular.

### A simple `SKILL.md` anatomy

```markdown
---
name: frontend-design-review
description: Review a frontend screen for visual hierarchy, usability, responsiveness, and accessibility.
---

# Goal
Define the result the skill should produce.

# When to use
Describe the task signals that should activate the skill.

# Inputs
List the files, screenshots, requirements, and constraints needed.

# Workflow
Provide a numbered procedure with decision points.

# Quality gates
Require evidence: screenshots, tests, comparisons, or a checklist.

# Output
Specify the exact format and level of detail expected.
```

---

<a id="transcript-to-skill"></a>

## 3. Turning Videos into Custom Skills 🎬

A strong tutorial can become a reusable workflow instead of a video you forget after watching once.

When you need a skill for a specific task—such as frontend design, onboarding, testing, accessibility, or code review—find a high-quality tutorial, extract the transcript, and use an AI assistant to separate durable principles from creator-specific commentary.

### Transcript tool

[YouTube to Transcript](https://youtubetotranscript.com/) lets you paste a YouTube URL and retrieve a copyable transcript. You can then summarize, question, or convert the transcript into a reusable process.

### Transcript-to-skill workflow

1. **Choose a strong source.** Prefer a tutorial with a clear method, examples, tradeoffs, and evidence—not only opinions or tool promotion.
2. **Extract the transcript.** Remove sponsor sections, repeated introductions, and unrelated tangents.
3. **Ask for analysis first.** Have ChatGPT identify principles, steps, decision rules, failure modes, examples, and unsupported claims before drafting anything.
4. **Define your environment.** Explain your stack, preferred tools, output format, risk tolerance, and when the agent should ask for approval.
5. **Draft the skill.** Turn the best ideas into triggers, inputs, a procedure, quality gates, and an output contract.
6. **Test it on a real task.** Run the skill against a known problem and compare the result with and without the skill.
7. **Revise from failures.** If the agent skips steps, overreaches, or produces generic output, update the skill to prevent that exact failure.

> [!CAUTION]
> Do not copy a transcript directly into a skill. Transcripts are conversational and often contain repetition, assumptions, outdated details, and anecdotes. A skill should be shorter, explicit, testable, and tailored to your environment.

### What the AI should extract

- The outcome the workflow is trying to produce
- Preconditions and required inputs
- The sequence of actions and decision points
- Quality standards and verification methods
- Common failure modes and recovery steps
- Which advice is universal versus tied to one tool or version
- What should require human approval

---

<a id="model-routing"></a>

## 4. Model Routing and Instruction Files 🧭

Use the strongest model only where it creates meaningful value. Route routine work to the lowest-cost model that reliably meets the quality bar.

Modern model families are increasingly specialized. One model may be better at planning and coordinating agents, while another may be faster or more efficient for implementation, summarization, search, or repetitive review. The important skill is not memorizing model names—it is learning how to evaluate and route work.

> [!IMPORTANT]
> Model names and capabilities change. If your tools expose labels such as Fable/Sonnet or Sol/Luna/Terra, document what each tier is actually good at in your workflow. Re-test after major model updates instead of assuming an old routing table is still correct.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="https://media.giphy.com/media/l0Iy9iqThC2ueLTkA/giphy_s.gif">
    <img src="https://media.giphy.com/media/l0Iy9iqThC2ueLTkA/giphy-downsized.gif" width="420" alt="Silicon Valley Not Hotdog classifier result">
  </picture>
  <br>
  <sub>Classification is easy until it isn’t. 🌭</sub>
</p>

### A practical instruction-file workflow

1. **Capture the current setup.** Take a screenshot or copy the model descriptions, usage limits, available modes, and existing instruction file.
2. **Ask clarifying questions.** Have ChatGPT ask what you optimize for: quality, speed, token usage, autonomy, review depth, or cost.
3. **Generate an optimized `CLAUDE.md`.** Create explicit defaults, escalation rules, sub-agent limits, verification requirements, and cleanup expectations.
4. **Re-feed the result.** Give the new `CLAUDE.md` back to ChatGPT and ask it to translate the same operating principles into `AGENTS.md` for GPT or Codex.
5. **Test with representative tasks.** Try a small bug fix, a feature, a design task, a research task, and a review task. Record where routing succeeds or wastes usage.
6. **Update the rules.** Adjust based on evidence, not preference. The goal is predictable output without unnecessary premium-model usage.

### Routing worksheet

| Task type | Default need | Start with | Escalate when | Verify with |
| --- | --- | --- | --- | --- |
| **Orchestration and planning** | Long-horizon reasoning and decomposition | Planning-oriented model | Dependencies are unclear or agents conflict | Plan review and acceptance criteria |
| **Routine implementation** | Fast, accurate code changes | Efficient coding model | Architecture or risky migration is involved | Tests and diff review |
| **Research** | Source quality and synthesis | Research-capable model | Sources disagree or stakes are high | Primary sources and citations |
| **Design critique** | Visual judgment and product context | Strong multimodal model | Output is generic or inconsistent | Screenshots and design checklist |
| **Summaries and cleanup** | Low ambiguity and speed | Cheapest reliable tier | Important details are being lost | Spot-check against source |
| **Final review** | Independent skepticism | A different strong model | Risk remains after one review | Tests, screenshots, citations, and checklist |

### What belongs in `CLAUDE.md` or `AGENTS.md`

- **Purpose and priorities:** What the project is and what “good” means
- **Default model policy:** Which tier handles routine work and when to escalate
- **Agent policy:** When sub-agents are allowed, how many, and how their work is reviewed
- **Workflow:** Plan, implement, test, review, document, and clean up
- **Quality gates:** Tests, screenshots, linting, accessibility, citations, or user approval
- **Context rules:** Which specs, ADRs, design docs, and issue trackers must be read first
- **Resource limits:** Avoid unnecessary parallelism, repeated research, or premium-model usage
- **Completion standard:** Do not claim completion without evidence, and remove stale artifacts

---

<a id="learning-loops"></a>

## 5. Learning Loops and the Ralph Mindset 🔁

Think less about one perfect prompt and more about a system that repeatedly performs, checks, and improves work.

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="https://media.giphy.com/media/NAM3EJ5MPNMrAhKYo6/giphy_s.gif">
    <img src="https://media.giphy.com/media/NAM3EJ5MPNMrAhKYo6/giphy-downsized.gif" width="420" alt="Severance employees working at retro computer terminals">
  </picture>
  <br>
  <sub>The work is mysterious and important. 💾</sub>
</p>

### Resources

- [Everything Is a Ralph Loop — Geoffrey Huntley](https://ghuntley.com/loop/)
- [Ralph loop video](https://www.youtube.com/watch?v=iJVJwmCKW9o&t=1s)

A Ralph-style loop is not simply “let the agent run forever.” It is a controlled cycle with a bounded task, persistent project state, a way to verify the result, and a clear rule for what happens next.

### The loop

```text
READ → DO → CHECK → RECORD → IMPROVE → REPEAT
```

| Stage | Purpose |
| --- | --- |
| **1. Read** | Load the goal, current state, and relevant specifications. |
| **2. Do** | Perform one bounded task or state transition. |
| **3. Check** | Verify the result using tests, review, screenshots, or another objective check. |
| **4. Record** | Save progress in a commit, issue, file, or durable note. |
| **5. Improve** | Update the loop, skill, prompt, or specification based on what failed. |

### Rules for a useful loop

- **One transition at a time:** Each cycle should have a clear, bounded objective.
- **Persistent state:** Store progress in files, issues, commits, or another durable source—not only chat context.
- **Objective checks:** Use tests, screenshots, linting, comparison criteria, or reviews.
- **Failure becomes instruction:** Update the prompt, skill, spec, or automation so the same mistake is less likely next time.
- **Stop conditions:** Define completion, escalation, rate-limit, and human-approval rules.
- **Context discipline:** Load only the context needed for the next task to reduce drift and token waste.

> [!TIP]
> The engineering value is in watching the loop. The first version will fail. Observe whether the cause was missing context, weak acceptance criteria, no verification, incorrect routing, or a task that was too large. Improve the system—not only the latest output.

### Example: frontend improvement loop

1. Read the approved screen requirements and `DESIGN.md`.
2. Implement one screen or one clearly bounded visual issue.
3. Render the screen at the required device sizes.
4. Run accessibility and interaction checks.
5. Compare screenshots against the design criteria.
6. Record the result, fix the highest-severity gap, and repeat.

---

<a id="design-md"></a>

## 6. `DESIGN.md` for Consistent Product Design 🎨

A `DESIGN.md` gives the agent a reusable visual language so every screen does not become a generic one-off composition.

It is a project document that describes the visual system and the reasoning behind it. It can include colors, typography, spacing, layout principles, components, interaction patterns, responsive behavior, accessibility rules, imagery, and examples of what to avoid.

### Resources

- [getdesign.md](https://getdesign.md/) — Examples and design-system analyses for AI coding agents
- [Google Stitch `DESIGN.md` specification](https://stitch.withgoogle.com/docs/design-md/specification) — A structured approach for communicating design decisions and visual language to AI-assisted workflows

### What a useful `DESIGN.md` should contain

- **Design intent:** The feeling, audience, and product personality
- **Visual foundations:** Color roles, typography, spacing, shape, elevation, and iconography
- **Composition:** Grid, density, hierarchy, page rhythm, navigation, and responsive behavior
- **Components:** Buttons, cards, forms, lists, empty states, alerts, tabs, and data displays
- **Interaction:** Hover, focus, loading, error, success, animation, and transition behavior
- **Accessibility:** Contrast, text size, touch targets, keyboard behavior, reduced motion, and screen-reader expectations
- **Do and do-not examples:** Concrete examples that prevent generic AI defaults
- **Review checklist:** The standards every new screen must pass before approval

### How to build one

1. **Collect references.** Choose a small set of products or screens and explain what you like about each.
2. **Analyze the system.** Ask the AI to identify composition, hierarchy, typography, spacing, components, interaction patterns, and accessibility—not only colors.
3. **Clarify originality.** Use references as design-language inspiration, not as permission to copy trademarks, assets, or exact layouts.
4. **Write the specification.** Turn observations into reusable rules and component guidance.
5. **Generate and compare.** Create screens, render them, compare against the document, and update the document when the rules are ambiguous.

> [!NOTE]
> `DESIGN.md` and skills work together. Use `DESIGN.md` for the product’s persistent visual language. Use a design-review skill for the repeatable process that checks whether a new screen follows that language.

---

<a id="four-week-plan"></a>

## 7. A Four-Week Learning Plan 🗓️

Build one useful layer at a time and finish each week with a real artifact.

### Week 1 — Observe and annotate

- Watch two videos from the recommended creators.
- Capture one workflow from each video using the note-taking format.
- Follow related public posts and identify one technique worth testing.
- **Deliverable:** A one-page “What I am changing in my workflow” note.

### Week 2 — Install and test skills

- Read the Superpowers and Matt Pocock repositories before installing anything.
- Choose two skills tied to current work, such as planning, debugging, TDD, or design review.
- Run the same task with and without the skill.
- **Deliverable:** A comparison showing quality, time, token use, and failure modes.

### Week 3 — Create routing rules

- Inventory the models and modes available in your tools.
- Define defaults for planning, implementation, research, design, summarization, and final review.
- Update `CLAUDE.md` and `AGENTS.md` with escalation and quality rules.
- **Deliverable:** A tested routing table plus updated instruction files.

### Week 4 — Build a loop and a `DESIGN.md`

- Choose one small project or feature.
- Create a `DESIGN.md` or another persistent specification.
- Run a bounded build-check-record-improve loop.
- **Deliverable:** An improved project plus a written list of changes made to the loop.

> [!TIP]
> Measure learning by artifacts. At the end of four weeks, you should have annotated notes, tested skills, instruction files, a routing table, a `DESIGN.md`, and at least one documented loop—not merely a longer bookmark list.

---

<a id="prompt-templates"></a>

## 8. Reusable Prompt Templates 🛠️

Use these as starting points, then add your stack, constraints, and quality bar.

<details>
<summary><strong>Prompt 1 — Turn a video transcript into a skill</strong></summary>

```text
Analyze the transcript below as source material for a reusable agent skill. Do not draft the skill immediately.

First, identify:
1. The durable principles and workflow steps
2. Required inputs and preconditions
3. Decision rules and tradeoffs
4. Quality checks and evidence
5. Common failure modes and recovery steps
6. Advice that is tool-specific, outdated, promotional, or unsupported
7. Questions you need to ask about my environment

After I answer, create a concise SKILL.md with a clear trigger, goal, inputs, numbered workflow, quality gates, boundaries, and exact output format. Make it adaptable rather than copying the speaker’s wording.

Transcript:
[PASTE TRANSCRIPT]
```

</details>

<details>
<summary><strong>Prompt 2 — Optimize CLAUDE.md for model routing</strong></summary>

```text
Review my current model options, usage limits, project needs, and CLAUDE.md. Ask focused clarifying questions before rewriting anything.

Optimize for:
- Strong output quality without unnecessary premium-model usage
- Clear defaults and escalation rules
- Limited, intentional use of sub-agents
- Planning before implementation when risk is meaningful
- Tests, screenshots, citations, or other evidence before completion
- Cleanup of worktrees, build artifacts, simulators, and temporary files
- Concise updates and durable project state

Then produce a complete replacement CLAUDE.md and a short explanation of the routing decisions. Treat model names and capabilities as versioned information and flag anything that should be revalidated later.
```

</details>

<details>
<summary><strong>Prompt 3 — Convert CLAUDE.md principles into AGENTS.md</strong></summary>

```text
Use the CLAUDE.md below as the source of operating principles, but adapt it for GPT/Codex rather than copying it mechanically.

Preserve the intent around model routing, context management, planning, implementation, reviews, evidence, resource usage, sub-agents, cleanup, and completion standards. Replace Claude-specific commands or assumptions with the correct Codex/GPT equivalents.

Return a complete AGENTS.md that is clear, enforceable, and avoids duplicated or contradictory instructions.

CLAUDE.md:
[PASTE FILE]
```

</details>

<details>
<summary><strong>Prompt 4 — Create a DESIGN.md from references</strong></summary>

```text
I am building [PRODUCT] for [AUDIENCE]. Analyze the reference products or screens I provide and create an original DESIGN.md that captures the design language without copying protected assets, trademarks, or exact layouts.

Analyze:
- Product personality and emotional tone
- Information hierarchy and composition
- Typography roles and scale
- Spacing, density, shape, and elevation
- Color roles, not only color values
- Navigation and responsive behavior
- Components and states
- Motion and interaction patterns
- Accessibility expectations
- Generic AI design patterns to avoid

Ask clarifying questions, then produce a reusable DESIGN.md with design principles, foundations, component guidance, interaction rules, do and do-not examples, and a review checklist.
```

</details>

<details>
<summary><strong>Prompt 5 — Design a safe Ralph-style loop</strong></summary>

```text
Design a bounded iterative loop for this goal: [GOAL].

The loop must:
- Perform one clearly defined task or state transition per cycle
- Read durable project state before acting
- Use the minimum necessary context
- Select the appropriate model for the task
- Verify output with objective evidence
- Record progress in files, issues, commits, or another persistent system
- Stop on ambiguity, risk, rate limits, or required human approval
- Convert observed failures into updated instructions or checks
- Avoid uncontrolled recursion or endless token usage

Return the state machine, inputs, outputs, stop conditions, verification gates, failure handling, and an example cycle.
```

</details>

---

<a id="resource-directory"></a>

## 9. Resource Directory 🔗

| Resource | Type | Link |
| --- | --- | --- |
| Codex | Coding agent | [Official site](https://openai.com/codex/) |
| Claude | Design and AI assistant | [Claude](https://claude.ai/) |
| Mobbin MCP | Product-design research MCP | [MCP page](https://mobbin.com/mcp) |
| Astro ASO MCP | App Store research MCP | [Documentation](https://tryastro.app/docs/mcp/) |
| App Store Connect CLI (`asc`) | App Store release automation | [GitHub](https://github.com/rorkai/App-Store-Connect-CLI) |
| Building Goli in a week | My AI workflow case study | [LinkedIn](https://www.linkedin.com/posts/kaisdewani_ai-buildinpublic-ios-ugcPost-7449791130717614080-sskN/?utm_source=share&utm_medium=member_android&rcm=ACoAACfLdeYBZ9F1p2I3FfasSV4z-WCdwvlkvhg) |
| Theo — t3.gg | Creator and learning | [YouTube](https://www.youtube.com/@t3dotgg/videos) |
| Ben Davis | Creator and learning | [YouTube](https://www.youtube.com/@bmdavis419) |
| Superpowers by obra | Skill repository | [GitHub](https://github.com/obra/superpowers) |
| Skills for Real Engineers by Matt Pocock | Skill repository | [GitHub](https://github.com/mattpocock/skills) |
| Matt Pocock skills workflow tutorial | Video | [YouTube](https://www.youtube.com/watch?v=M6mYodf0dJM) |
| YouTube to Transcript | Transcript utility | [Website](https://youtubetotranscript.com/) |
| Everything Is a Ralph Loop | Article | [Website](https://ghuntley.com/loop/) |
| Ralph loop video | Video | [YouTube](https://www.youtube.com/watch?v=iJVJwmCKW9o&t=1s) |
| getdesign.md | `DESIGN.md` examples | [Website](https://getdesign.md/) |
| Google Stitch `DESIGN.md` specification | Specification | [Documentation](https://stitch.withgoogle.com/docs/design-md/specification) |
| The Agent Skills Directory | Skill directory | [skills.sh](https://www.skills.sh/) |
| X | Public creator posts | [Website](https://x.com/) |
| xcancel | Third-party public post viewer | [Website](https://xcancel.com/) |

## Responsible Use 🛡️

- The toolset above is a dated personal snapshot. Plans, prices, usage multipliers, MCP availability, and product capabilities can change quickly.
- Model capabilities, product names, prices, and limits can change quickly. Revalidate routing rules periodically.
- Respect creator copyright and platform terms when using transcripts. Use transcripts for analysis and transformation, not wholesale republication.
- Third-party transcript tools and alternate social viewers are not official services. Do not enter sensitive credentials unless you trust the provider.
- Never paste secrets, customer data, proprietary code, or private documents into a model or service without appropriate approval and controls.
- Treat popular repositories as starting points, not automatic authority. Review, test, and adapt every skill to your environment.

---

## Your Next Action ✅

Pick one current task, choose one relevant resource, and convert what you learn into a tested artifact: a skill, instruction-file rule, routing decision, `DESIGN.md` update, or verification step.

---

<div align="center">

**Learn deliberately. Build small. Verify everything. Improve the system.**

<sub>If this guide helps you, revisit it after each project and add what you learned.</sub>

[Back to the top](#top)

</div>
