from datetime import date
from typing import List
from fastapi import HTTPException
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

from reddit_planner.domain import CompanyInfo, Persona, Query, WeeklyCalendar, TopicIntent, CommentPlan, PostPlan
from reddit_planner.planner import Planner, PlannerConfig, PlanningError
from reddit_planner.llm_client import generate_post_text, generate_comment_text


from pydantic import BaseModel
from typing import List



# =====================================================
# 🚀 Create FastAPI app FIRST — must exist before mount
# =====================================================
app = FastAPI(
    title="Reddit Content Planner",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://reddit-planner-two.vercel.app/",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =====================================================
# Pydantic models
# =====================================================



class CompanyIn(BaseModel):
    name: str
    description: str
    website: HttpUrl
    subreddits: List[str]
    posts_per_week: int


class PersonaIn(BaseModel):
    id: str
    name: str
    description: str
    max_posts_per_week: int = 5
    max_comments_per_week: int = 15


class QueryIn(BaseModel):
    id: str
    text: str
    priority: int = 1


class PlanWeekRequest(BaseModel):
    company: CompanyIn
    personas: List[PersonaIn]
    queries: List[QueryIn]
    start_date: date
    max_posts_per_subreddit_per_week: int = 3
    comments_per_post: int = 2
    use_llm: bool = False


class PlanNextWeekRequest(BaseModel):
    company: CompanyIn
    personas: List[PersonaIn]
    queries: List[QueryIn]
    previous_weeks: List[dict]
    max_posts_per_subreddit_per_week: int = 3
    comments_per_post: int = 2
    use_llm: bool = False  # NEW


# =====================================================
# Helper to reconstruct WeeklyCalendar from dict
# =====================================================

def weekly_calendar_from_dict(raw: dict) -> WeeklyCalendar:
    start_date = date.fromisoformat(raw["start_date"])
    end_date = date.fromisoformat(raw["end_date"])

    posts = []
    for p in raw.get("posts", []):
        topic_intent = TopicIntent(
            query_id=p["query_id"],
            query_text=p["query_text"],
            intent=p["intent"],
        )

        comment_plans = [
    CommentPlan(
        persona_id=c["persona_id"],
        role=c["role"],
        template=c.get("template", ""),
    )
    for c in p.get("comment_plans", [])
]

        posts.append(
            PostPlan(
                post_id=p["post_id"],
                day=date.fromisoformat(p["day"]),
                subreddit=p["subreddit"],
                poster_persona_id=p["poster_persona_id"],
                topic_intent=topic_intent,
                title_template=p["title_template"],
                body_template=p["body_template"],
                comment_plans=comment_plans,
                query_id=p["query_id"],
                metadata=p.get("metadata", {}),
            )
        )

    return WeeklyCalendar(start_date=start_date, end_date=end_date, posts=posts)


# =====================================================
# Endpoints
# =====================================================

@app.post("/plan-week")
def plan_week(req: PlanWeekRequest):
    try:
        company = CompanyInfo(
            name=req.company.name,
            description=req.company.description,
            website=str(req.company.website),
            subreddits=req.company.subreddits,
            posts_per_week=req.company.posts_per_week,
        )

        personas = [
            Persona(
                id=p.id,
                name=p.name,
                description=p.description,
                max_posts_per_week=p.max_posts_per_week,
                max_comments_per_week=p.max_comments_per_week,
            )
            for p in req.personas
        ]

        queries = [
            Query(id=q.id, text=q.text, priority=q.priority)
            for q in req.queries
        ]

        planner = Planner(
            PlannerConfig(
                max_posts_per_subreddit_per_week=req.max_posts_per_subreddit_per_week,
                comments_per_post=req.comments_per_post,
            )
        )

        week = planner.plan_week(
            company=company,
            personas=personas,
            queries=queries,
            start_date=req.start_date,
        )

        data = week.to_dict()

        if getattr(req, "use_llm", False):
            if not os.getenv("OPENAI_API_KEY"):
                raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set on the backend")

            try:
                for post in data.get("posts", []):
                    llm_title, llm_body = generate_post_text(
                        post,
                        company_name=company.name,
                        company_description=company.description,
                        company_website=company.website,
                    )
                    post["llm_title"] = llm_title
                    post["llm_body"] = llm_body
                
                    cps = post.get("comment_plans", []) or []
                    for i, comment in enumerate(cps):
                        comment["llm_text"] = ""
                        try:
                            llm_comment = generate_comment_text(
                                post,
                                comment,
                                company_name=company.name,
                                company_description=company.description,
                                company_website=company.website,
                            )
                            comment["llm_text"] = (llm_comment or "").strip()

                        except Exception as e:
                            # Do not skip silently: put the reason into the response
                            comment["llm_error"] = f"{type(e).__name__}: {e}"   
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"LLM generation failed: {type(e).__name__}: {e}")


        return data


    except PlanningError as e:
        # Expected planning issues (validation)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # Unexpected bugs -> still JSON
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")


@app.post("/plan-next-week")
def plan_next_week(req: PlanNextWeekRequest):
    try:
        company = CompanyInfo(
            name=req.company.name,
            description=req.company.description,
            website=str(req.company.website),
            subreddits=req.company.subreddits,
            posts_per_week=req.company.posts_per_week,
        )

        personas = [
            Persona(
                id=p.id,
                name=p.name,
                description=p.description,
                max_posts_per_week=p.max_posts_per_week,
                max_comments_per_week=p.max_comments_per_week,
            )
            for p in req.personas
        ]

        queries = [
            Query(id=q.id, text=q.text, priority=q.priority)
            for q in req.queries
        ]

        previous_weeks = [weekly_calendar_from_dict(w) for w in req.previous_weeks]

        planner = Planner(
            PlannerConfig(
                max_posts_per_subreddit_per_week=req.max_posts_per_subreddit_per_week,
                comments_per_post=req.comments_per_post,
            )
        )

        week = planner.plan_next_week(
            company=company,
            personas=personas,
            queries=queries,
            previous_weeks=previous_weeks,
        )

        return week.to_dict()

    except PlanningError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")
# =====================================================
# Mount static UI (AFTER app is created)
# =====================================================

app.mount("/", StaticFiles(directory="app/static", html=True), name="static")
