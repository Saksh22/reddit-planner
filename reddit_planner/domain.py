from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Dict, Any



@dataclass
class CompanyInfo:
    name: str
    description: str
    website: str
    subreddits: List[str]
    posts_per_week: int


@dataclass
class Persona:
    id: str
    name: str
    description: str
    max_posts_per_week: int = 5
    max_comments_per_week: int = 15


@dataclass
class Query:
    id: str
    text: str
    priority: int = 1




INTENT_TYPES = [
    "beginner_question",
    "comparison",
    "pitfall",
    "how_to",
    "story",
]


@dataclass
class TopicIntent:
    query_id: str
    query_text: str
    intent: str
    rationale: str = ""


@dataclass
class CommentPlan:
    persona_id: str
    role: str
    template: str = ""


@dataclass
class PostPlan:
    post_id: str
    day: date
    subreddit: str
    poster_persona_id: str
    topic_intent: TopicIntent
    title_template: str
    body_template: str
    comment_plans: List[CommentPlan] = field(default_factory=list)
    # NOTE: multiple keywords per post
    keyword_ids: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class WeeklyCalendar:
    start_date: date
    end_date: date
    posts: List[PostPlan] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "posts": [
                {
                    "post_id": p.post_id,
                    "day": p.day.isoformat(),
                    "subreddit": p.subreddit,
                    "poster_persona_id": p.poster_persona_id,
                    "keyword_ids": p.keyword_ids,
                    "intent": p.topic_intent.intent,
                    "query_text": p.topic_intent.query_text,
                    "title_template": p.title_template,
                    "body_template": p.body_template,
                    "comment_plans": [
                        {
                            "persona_id": c.persona_id,
                            "role": c.role,
                            "template": c.template,
                        }
                        for c in p.comment_plans
                    ],
                    "metadata": p.metadata,
                }
                for p in self.posts
            ],
        }
