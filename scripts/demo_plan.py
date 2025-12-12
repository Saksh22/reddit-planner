# scripts/demo_plan.py
from datetime import date

from reddit_planner.domain import CompanyInfo, Persona, Query
from reddit_planner.planner import Planner, PlannerConfig


def make_sample_data():
    company = CompanyInfo(
        name="Slideforge",
        description="AI-powered presentation tooling.",
        website="https://slideforge.ai",
        subreddits=["r/PowerPoint", "r/consulting", "r/presentations"],
        posts_per_week=5,
    )

    personas = [
        Persona(id="p1", name="OpsManager", description="Ops manager overwhelmed with slides."),
        Persona(id="p2", name="ConsultantPro", description="Consultant obsessed with clean decks."),
        Persona(id="p3", name="FounderPitch", description="Founder constantly pitching."),
    ]

    queries = [
        Query(id="q1", text="best AI presentation maker", priority=3),
        Query(id="q2", text="automate slide creation", priority=2),
        Query(id="q3", text="consulting slide deck templates", priority=1),
    ]

    return company, personas, queries


def main():
    company, personas, queries = make_sample_data()
    planner = Planner(PlannerConfig(max_posts_per_subreddit_per_week=2, comments_per_post=2))

    week1 = planner.plan_week(
        company=company,
        personas=personas,
        queries=queries,
        start_date=date(2025, 1, 6),
        previous_weeks=[],
    )

    print(f"Week 1: {week1.start_date} -> {week1.end_date}")
    for p in week1.posts:
        print(
            f"{p.post_id} | {p.day} | {p.subreddit} | poster={p.poster_persona_id} | "
            f"query={p.topic_intent.query_id} ({p.topic_intent.intent})"
        )

    week2 = planner.plan_next_week(
        company=company,
        personas=personas,
        queries=queries,
        previous_weeks=[week1],
    )

    print(f"\nWeek 2: {week2.start_date} -> {week2.end_date}")
    for p in week2.posts:
        print(
            f"{p.post_id} | {p.day} | {p.subreddit} | poster={p.poster_persona_id} | "
            f"query={p.topic_intent.query_id} ({p.topic_intent.intent})"
        )


if __name__ == "__main__":
    main()
