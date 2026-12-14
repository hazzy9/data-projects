# English Speaking Practice Platform

A web app that lets an English learner practise speaking between lessons. The learner records an answer, gets AI feedback straight away, and later receives the teacher's reviewed feedback, all in one place.

**Stack:** Cloudflare Pages · Pages Functions · D1 (SQLite) · Workers AI (Whisper, Llama 3.1) · JavaScript · Git-based deployment
**Status:** Built in 2026 and used with one student; currently paused. Source code is private (see [Code](#code)).

---

## Problem

Speaking is the hardest English skill to practise alone. 
Between lessons, learners have no one to answer and no feedback on what they said. A teacher who wants to help between sessions ends up with recordings in chat apps and no structured way to review them.

## What I built

Two pages that share one database:

**Student page**
- Shows one open-ended question at a time (for example, *"Describe your ideal holiday"*).
- The student records a spoken answer in the browser.
- Whisper transcribes the recording and Llama 3.1 returns first-pass feedback on the answer.
- The student can come back later to read the teacher's final feedback on each session.

**Teacher page** (password-protected)
- Lists each practice session with the recording, the transcript and the AI feedback.
- The teacher edits or replaces the AI feedback before the student sees the final version.
- Manages question sets (for example, daily topics, business English, vocabulary from class) with one set active at a time, and sets a daily question limit for the student.

The AI gives the student an immediate response; the teacher's review is the quality layer on top.

## Improving it from user feedback

After the platform went live, the student said the questions were starting to repeat. I responded with three changes:

1. **Behaviour tracking.** The app logs how the student uses it, such as how often they skip to a new question. This shows when a question set is running out of useful material.
2. **Low-question alert.** The teacher page flags when the active set is running low on unused questions, so I can add more before the student runs out.
3. **Faster question setup.** An easier way to add relevant questions to a set, so keeping the content fresh takes less time.

## Architecture

```mermaid
flowchart LR
    S[Student page] --> F[Pages Functions<br/>API]
    T[Teacher page<br/>password-protected] --> F
    F --> D[(D1 / SQLite<br/>questions, sessions,<br/>feedback, usage events)]
    F --> W[Workers AI]
    W --> WH[Whisper<br/>speech-to-text]
    W --> L[Llama 3.1<br/>feedback]
```

**Design choices**
- **Open model on Cloudflare (Llama 3.1 via Workers AI).** I chose this to keep testing cheap while the idea was being validated. Because every piece of feedback passes through teacher review, a smaller open model was good enough at this stage; a stronger model is a later upgrade.
- **Serverless, single provider.** Hosting, API, database and AI inference all run on Cloudflare, which keeps setup and running costs low for a one-person project.
- **Safe changes to a live app.** Once the student was using the production site, I moved to a branch-based workflow: changes deploy first to a separate preview URL with its own preview database, and are merged to production only after testing.

## Screenshots

*Screenshots use test data from the preview environment; no real student data is shown.*

| Student: answering a question | Student: transcript and AI feedback |
|---|---|
| ![Student answering a question](images/01-student-question.png) | ![Transcript and AI feedback](images/02-ai-feedback.png) |

| Teacher: reviewing and editing feedback | Teacher: question sets and low-question alert |
|---|---|
| ![Teacher review screen](images/03-teacher-review.png) | ![Question sets and alert](images/04-question-sets-alert.png) |

## Code

The source code is kept private because I plan to develop the platform further. It is available on request.

The code was written with AI coding assistance to speed up development; the product design, feature decisions and review of every change were mine.

## What I plan to do next

- **Upgrade the feedback model** and compare its output against my own teacher feedback, to measure how much editing each model needs.
- **Use the behaviour data more directly**, for example by choosing the next question based on what the student has skipped or struggled with.
- **Open it to more learners and teachers**, which would need proper accounts and per-teacher question sets.
