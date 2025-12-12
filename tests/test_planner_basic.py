from datetime import date

from reddit_planner.domain import CompanyInfo, Persona, Query, WeeklyCalendar
from reddit_planner.planner import Planner, PlannerConfig, PlanningError


def make_sample_data():
    company = CompanyInfo(
        name="Slideforge",
        description="AI-powered slide tool",
        website="https://slideforge.ai",
        subreddits=["r/PowerPoint", "r/consulting"],
        posts_per_week=4,
    )

    personas = [
        Persona(id="p1", name="OpsManager", description="ops"),
        Persona(id="p2", name="Consultant", description="consultant"),
        Persona(id="p3", name="Founder", description="founder"),
    ]

    queries = [
        Query(id="q1", text="best AI presentation maker", priority=3),
        Query(id="q2", text="automate slide creation", priority=2),
    ]

    return company, personas, queries


def test_plan_week_basic():
    company, personas, queries = make_sample_data()
    planner = Planner(PlannerConfig(max_posts_per_subreddit_per_week=3))

    week = planner.plan_week(
        company=company,
        personas=personas,
        queries=queries,
        start_date=date(2025, 1, 6),
        previous_weeks=[],
    )

    # correct number of posts
    assert len(week.posts) == company.posts_per_week

    # all posts have valid personas and subreddits
    persona_ids = {p.id for p in personas}
    subreddits = set(company.subreddits)

    for post in week.posts:
        assert post.poster_persona_id in persona_ids
        assert post.subreddit in subreddits
        assert post.topic_intent.intent is not None
        assert post.query_id == post.topic_intent.query_id


def test_plan_next_week_uses_new_intents():
    company, personas, queries = make_sample_data()
    planner = Planner(PlannerConfig(max_posts_per_subreddit_per_week=3))

    week1 = planner.plan_week(
        company=company,
        personas=personas,
        queries=queries,
        start_date=date(2025, 1, 6),
        previous_weeks=[],
    )

    week2 = planner.plan_next_week(
        company=company,
        personas=personas,
        queries=queries,
        previous_weeks=[week1],
    )

    pairs_week1 = {
        (p.query_id, p.topic_intent.intent) for p in week1.posts
    }
    pairs_week2 = {
        (p.query_id, p.topic_intent.intent) for p in week2.posts
    }

    # At least one (query, intent) combination should differ between weeks
    assert pairs_week1 != pairs_week2


def test_overposting_limit_enforced():
    company, personas, queries = make_sample_data()
    # Force low per-subreddit cap
    planner = Planner(PlannerConfig(max_posts_per_subreddit_per_week=1))

    # 4 posts but only 2 subreddits, max 1 per subreddit -> should fail
    company.posts_per_week = 4

    try:
        planner.plan_week(
            company=company,
            personas=personas,
            queries=queries,
            start_date=date(2025, 1, 6),
            previous_weeks=[],
        )
        # If we get here, no error was raised -> fail the test
        assert False, "Expected PlanningError due to overposting, but none was raised."
    except PlanningError:
        pass
