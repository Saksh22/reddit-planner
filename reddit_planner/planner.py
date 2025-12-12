from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Iterable, Set, Tuple

from .domain import (
    CompanyInfo,
    Persona,
    Query,
    TopicIntent,
    PostPlan,
    CommentPlan,
    WeeklyCalendar,
    INTENT_TYPES,
)


@dataclass
class PlannerConfig:
    max_posts_per_subreddit_per_week: int = 3
    comments_per_post: int = 2  # comment personas per post


class PlanningError(Exception):
    pass


class Planner:
    def __init__(self, config: PlannerConfig | None = None):
        self.config = config or PlannerConfig()

    # ---------- Public API ----------
    def _keyword_ids_for_post(
        self,
        primary: Query,
        all_queries: List[Query],
        max_keywords: int = 3,
    ) -> List[str]:
        """
        Attach multiple keyword IDs to a post:
        - always include the primary query
        - then add the highest-priority other queries, up to max_keywords total
        """
        # sort by priority DESC, id for determinism
        sorted_qs = sorted(all_queries, key=lambda q: (-q.priority, q.id))

        keyword_ids = [primary.id]
        for q in sorted_qs:
            if q.id == primary.id:
                continue
            if len(keyword_ids) >= max_keywords:
                break
            keyword_ids.append(q.id)

        return keyword_ids


    def plan_week(
        self,
        company: CompanyInfo,
        personas: List[Persona],
        queries: List[Query],
        start_date: date,
        previous_weeks: List[WeeklyCalendar] | None = None,
    ) -> WeeklyCalendar:
        if not personas:
            raise PlanningError("At least one persona is required.")
        if not company.subreddits:
            raise PlanningError("At least one subreddit is required in company.subreddits.")
        if not queries:
            raise PlanningError("At least one query is required.")
        if company.posts_per_week <= 0:
            raise PlanningError("Company posts_per_week must be > 0.")

        posts_per_week = company.posts_per_week
        prev_pairs = self._collect_used_query_intents(previous_weeks or [])

        topic_intents = self._expand_queries_to_topic_intents(
            queries,
            exclude_pairs=prev_pairs,
            needed=posts_per_week,
        )
        # sanity: always exactly posts_per_week topic intents
        topic_intents = topic_intents[:posts_per_week]

        days = self._generate_days(start_date, posts_per_week)
        subreddit_cycle = self._subreddit_cycle(company.subreddits)
        poster_cycle = self._persona_cycle(personas)
        commenter_cycle = self._persona_cycle(personas)

        posts: List[PostPlan] = []
        for idx, (day, topic_intent) in enumerate(zip(days, topic_intents), start=1):
            subreddit = next(subreddit_cycle)
            poster = next(poster_cycle)

            comment_personas = self._pick_comment_personas(
                commenter_cycle,
                personas,
                exclude_id=poster.id,
                count=self.config.comments_per_post,
            )

            post_id = f"P{idx}"
            title_template, body_template = self._build_templates(topic_intent)

            # primary + related keywords
            primary_query_id = topic_intent.query_id
            primary_query = next(q for q in queries if q.id == primary_query_id)

            try:
                primary_query = next(q for q in queries if q.id == primary_query_id)
            except StopIteration:
                raise PlanningError(f"TopicIntent refers to unknown query_id {primary_query_id!r}")

            keyword_ids = self._keyword_ids_for_post(primary_query, queries, max_keywords=3)

            comment_plans: List[CommentPlan] = []
            for i, cp in enumerate(comment_personas):
                role = self._default_comment_role(i)
                template = self._build_comment_template(topic_intent, role)
                comment_plans.append(
                    CommentPlan(
                        persona_id=cp.id,
                        role=role,
                        template=template,
                    )
                )

            post = PostPlan(
                post_id=post_id,
                day=day,
                subreddit=subreddit,
                poster_persona_id=poster.id,
                topic_intent=topic_intent,
                title_template=title_template,
                body_template=body_template,
                comment_plans=comment_plans,
                keyword_ids=keyword_ids,
                metadata={
                    "company_name": company.name,
                    "website": company.website,
                },
            )
            posts.append(post)

        week = WeeklyCalendar(
            start_date=start_date,
            end_date=start_date + timedelta(days=6),
            posts=posts,
        )

        self._validate_week(week, company, personas)
        return week

    def plan_next_week(
        self,
        company: CompanyInfo,
        personas: List[Persona],
        queries: List[Query],
        previous_weeks: List[WeeklyCalendar],
    ) -> WeeklyCalendar:
        if not previous_weeks:
            raise PlanningError("No previous weeks provided to plan_next_week.")

        last_week = max(previous_weeks, key=lambda w: w.start_date)
        next_start = last_week.start_date + timedelta(days=7)

        return self.plan_week(
            company=company,
            personas=personas,
            queries=queries,
            start_date=next_start,
            previous_weeks=previous_weeks,
        )

    # ---------- Internal helpers ----------

    def _collect_used_query_intents(
        self, weeks: Iterable[WeeklyCalendar]
    ) -> Set[Tuple[str, str]]:
        used: Set[Tuple[str, str]] = set()
        for week in weeks:
            for post in week.posts:
                qid = post.topic_intent.query_id
                intent = post.topic_intent.intent
                if qid and intent:
                    used.add((qid, intent))
        return used

    def _expand_queries_to_topic_intents(
        self,
        queries: List[Query],
        exclude_pairs: Set[Tuple[str, str]],
        needed: int,
    ) -> List[TopicIntent]:
        """
        Distribute TopicIntents across queries instead of exhausting the top-priority one.
        - sort queries by priority DESC, id
        - for each query, precompute remaining intents (excluding previously used)
        - then round-robin across queries, picking one intent at a time
        """
        # sort by priority DESC, then id for determinism
        sorted_queries = sorted(queries, key=lambda q: (-q.priority, q.id))

        # intents available per query
        remaining_intents_per_query: dict[str, list[str]] = {}
        for q in sorted_queries:
            intents = [
                intent
                for intent in INTENT_TYPES
                if (q.id, intent) not in exclude_pairs
            ]
            if intents:
                remaining_intents_per_query[q.id] = intents

        candidates: List[TopicIntent] = []

        # round-robin
        while len(candidates) < needed and any(remaining_intents_per_query.values()):
            for q in sorted_queries:
                intents = remaining_intents_per_query.get(q.id, [])
                if not intents:
                    continue
                intent = intents.pop(0)
                rationale = self._intent_rationale(intent)
                candidates.append(
                    TopicIntent(
                        query_id=q.id,
                        query_text=q.text,
                        intent=intent,
                        rationale=rationale,
                    )
                )
                if len(candidates) >= needed:
                    break

        # if we still don't have enough, reuse from the top
        if len(candidates) < needed and candidates:
            i = 0
            while len(candidates) < needed:
                candidates.append(candidates[i % len(candidates)])
                i += 1

        return candidates[:needed]

    def _generate_days(self, start_date: date, posts_per_week: int) -> List[date]:
        days: List[date] = []
        for i in range(posts_per_week):
            day_offset = (i * 7) // posts_per_week
            days.append(start_date + timedelta(days=day_offset))
        return days

    def _subreddit_cycle(self, subreddits: List[str]):
        i = 0
        while True:
            yield subreddits[i % len(subreddits)]
            i += 1

    def _persona_cycle(self, personas: List[Persona]):
        i = 0
        while True:
            yield personas[i % len(personas)]
            i += 1

    def _pick_comment_personas(
        self,
        commenter_cycle,
        personas: List[Persona],
        exclude_id: str,
        count: int,
    ) -> List[Persona]:
        """
        Pick exactly `count` personas for comments when possible.

        - Never use the poster (exclude_id).
        - If there are fewer than `count` available personas, reuse them in a round-robin.
        """
        # personas we are allowed to use
        available = [p for p in personas if p.id != exclude_id]

        if not available or count <= 0:
            return []

        # If enough unique personas, just take the first `count`
        if len(available) >= count:
            return available[:count]

        # Otherwise, repeat available in a simple cycle until we reach `count`
        chosen: List[Persona] = []
        i = 0
        while len(chosen) < count:
            chosen.append(available[i % len(available)])
            i += 1
        return chosen

    def _build_templates(self, topic_intent: TopicIntent) -> tuple[str, str]:
        base = topic_intent.query_text

        if topic_intent.intent == "beginner_question":
            title = "Beginner question about: {aspect} of " + base
            body = (
                "Context: I'm relatively new to this and struggling with {aspect}. "
                "What are some practical tips for {outcome} when it comes to " + base + "?"
            )
        elif topic_intent.intent == "comparison":
            title = "X vs Y for " + base + " – what actually works better?"
            body = (
                "I'm trying to decide between {option_a} and {option_b} for "
                + base
                + ". What tradeoffs should I be aware of?"
            )
        elif topic_intent.intent == "pitfall":
            title = "Common mistakes people make with " + base
            body = (
                "What are the biggest mistakes you see people make with "
                + base
                + "? Any horror stories or things to avoid?"
            )
        elif topic_intent.intent == "how_to":
            title = "How do you actually do {task} with " + base + "?"
            body = (
                "Looking for a step-by-step approach to {task} using "
                + base
                + ". What does your workflow look like?"
            )
        elif topic_intent.intent == "story":
            title = "Story time: your experience with " + base
            body = (
                "Curious to hear real stories about "
                + base
                + ". What happened, what worked, what failed?"
            )
        else:
            title = "Question about " + base
            body = "Any advice or experience with " + base + "?"

        return title, body

    def _default_comment_role(self, index: int) -> str:
        if index == 0:
            return "expert_helpful"
        elif index == 1:
            return "skeptical_pushback"
        else:
            return "follow_up_question"

    def _build_comment_template(self, topic_intent: TopicIntent, role: str) -> str:
        base = topic_intent.query_text
        intent = topic_intent.intent

        if role == "expert_helpful":
            return (
                "As a knowledgeable but non-salesy user, give a concrete, experience-based answer "
                f"to the post about '{base}' ({intent}). Include 1–2 specific examples or tips and "
                "avoid obvious shilling."
            )
        if role == "skeptical_pushback":
            return (
                "As a skeptical redditor, provide a respectful counterpoint about the post on "
                f"'{base}' ({intent}). Question assumptions or raise downsides without being rude."
            )
        if role == "follow_up_question":
            return (
                "As another curious user, ask a genuine follow-up that deepens the discussion about "
                f"'{base}' ({intent}). Reference something from the OP or a prior comment."
            )

        return f"As a regular user, add a natural, on-topic comment to the thread about '{base}' ({intent})."

    def _intent_rationale(self, intent: str) -> str:
        if intent == "beginner_question":
            return "Capture people who are just starting and searching for basic info."
        if intent == "comparison":
            return "Capture people comparing tools and ready to switch."
        if intent == "pitfall":
            return "Capture fear/avoidance and highlight expertise."
        if intent == "how_to":
            return "Capture people looking for implementation details."
        if intent == "story":
            return "Capture engagement via personal stories and case studies."
        return "General topical intent."

    def _related_queries(self, primary: Query, all_queries: List[Query], cap: int = 2) -> List[Query]:
        primary_tokens = set(primary.text.lower().split())
        related: List[Query] = []
        for q in all_queries:
            if q.id == primary.id:
                continue
            tokens = set(q.text.lower().split())
            if len(primary_tokens & tokens) >= 2:
                related.append(q)
        return related[:cap]

    # ---------- Validation / QA ----------

    def _validate_week(
        self,
        week: WeeklyCalendar,
        company: CompanyInfo,
        personas: List[Persona],
    ) -> None:
        counts = {}
        for post in week.posts:
            counts[post.subreddit] = counts.get(post.subreddit, 0) + 1

        for sub, c in counts.items():
            if c > self.config.max_posts_per_subreddit_per_week:
                raise PlanningError(
                    f"Subreddit {sub} has {c} posts, exceeding limit "
                    f"{self.config.max_posts_per_subreddit_per_week}."
                )

        persona_ids = {p.id for p in personas}
        for post in week.posts:
            if post.poster_persona_id not in persona_ids:
                raise PlanningError(
                    f"Post {post.post_id} references unknown poster persona {post.poster_persona_id}."
                )
            for cp in post.comment_plans:
                if cp.persona_id not in persona_ids:
                    raise PlanningError(
                        f"Post {post.post_id} has unknown commenter persona {cp.persona_id}."
                    )

        seen = set()
        for post in week.posts:
            key = (post.day, post.subreddit, post.poster_persona_id)
            if key in seen:
                raise PlanningError(
                    f"Duplicate (day, subreddit, poster) combination for {post.post_id}."
                )
            seen.add(key)
