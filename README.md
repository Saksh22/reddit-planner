# Reddit Mastermind  
**Production-grade Reddit content planning system**

Reddit Mastermind is a deterministic, testable planning engine that designs realistic Reddit discussion calendars for companies.  
It solves the hard problem most “growth tools” ignore: **coordination, authenticity, and long-term quality**.

This is not a bot.  
This is not a prompt wrapper.  
This is infrastructure for running Reddit as a serious acquisition channel.

---

## Why This Exists

High-performing Reddit strategies follow a pattern:

- A thoughtful post appears in the right subreddit  
- Real-sounding users engage naturally  
- Threads accumulate upvotes, comments, and search authority  
- Over time, those threads rank on Google and influence LLM answers  

Most teams fail because they:
- Overpost
- Reuse angles
- Sound coordinated
- Can’t scale without breaking realism

**Reddit Mastermind exists to solve that planning problem.**

---

## What This System Does

Given a company, personas, and goals, the system:

- Plans **natural Reddit conversations**, not just posts
- Coordinates multiple personas without synthetic behavior
- Enforces subreddit and cadence constraints
- Produces **week-over-week content calendars** that improve over time

Posting and commenting are assumed to already exist.  
This system decides **what should happen and when**.

---

## Inputs

- **Company Information**
  - Name, description, website
- **Personas (2+)**
  - Voice, intent, expertise level
- **Target Subreddits**
- **Keyword / Query Targets**
  - Questions worth owning on Reddit & Google
- **Posts per Week**
- **LLM Generation Toggle**
  - Enables or disables AI-written copy safely

---

## Outputs

- **Weekly Content Calendar**
  - Post title & body
  - Subreddit assignment
  - Primary poster persona
  - Secondary commenter personas
  - Scheduled day
- **Future Weeks**
  - Generated deterministically on demand
  - Designed to be cron-driven in production

Calendars are reproducible, inspectable, and scoreable for quality.

---

## System Architecture

### Frontend
- React (Vercel)
- Purpose:
  - Configure planning inputs
  - Trigger calendar generation
  - View results clearly
  - Safely toggle LLM usage

### Backend
- FastAPI (Render)
- Responsibilities:
  - Core planning algorithm
  - Persona coordination logic
  - Subreddit safety enforcement
  - Optional LLM text generation
- Clean API boundary between planning and execution

This separation allows:
- Deterministic planning
- Safe deployment
- Easy future automation

---

## Planning Algorithm (Conceptual)

1. **Input Normalization**
   - Validate constraints
   - Enforce subreddit limits
   - Reject unsafe configurations early

2. **Topic & Keyword Allocation**
   - Distribute angles across the week
   - Avoid overlap across subreddits
   - Preserve novelty across weeks

3. **Persona Coordination**
   - One natural author per thread
   - Secondary personas engage selectively
   - Guards against unnatural agreement loops

4. **Calendar Assembly**
   - Assign days deterministically
   - Preserve metadata for future weeks
   - Enable evaluation and iteration

5. **Optional LLM Pass**
   - Persona-specific voice
   - Can be fully disabled without breaking the system
   - Never required for correctness

---

## Quality Is a First-Class Constraint

This system explicitly prevents:

- Overposting in a subreddit
- Persona collisions or rapid replies
- Repetitive phrasing across weeks
- Keyword stuffing
- Manufactured consensus

Calendars are evaluated on a **human realism scale**:

- **3/10** → looks automated  
- **9/10** → indistinguishable from organic Reddit behavior  

If quality drops, the plan is rejected.

---

## Testing Philosophy

This project treats planning logic like production infrastructure.

### Tested Scenarios
- Different company archetypes
- Varying persona counts
- Sparse or aggressive subreddit targets
- Edge cases that cause most growth tools to fail

The goal is trust:  
If this were handed to a junior marketer, it should **not** create damage.

---


