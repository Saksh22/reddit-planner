# reddit_planner/llm_client.py
from __future__ import annotations

from typing import Dict, Tuple

import os
from openai import OpenAI


class LLMNotConfigured(Exception):
    """Raised when OPENAI_API_KEY is missing."""


def _get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise LLMNotConfigured("OPENAI_API_KEY not set; LLM integration disabled")
    
    return OpenAI()

from typing import Dict

def generate_comment_text(
    post: Dict,
    comment: Dict,
    company_name: str,
    company_description: str,
    company_website: str,
) -> str:
    """
    Generate a concrete Reddit comment based on the planned post + comment plan.
    Returns a single comment text string.
    """
    client = _get_client()

    subreddit = post.get("subreddit", "")
    title = post.get("llm_title") or post.get("title_template", "")
    body = post.get("llm_body") or post.get("body_template", "")
    persona_id = comment.get("persona_id", "")
    role = comment.get("role", "")
    template = comment.get("template", "")

    prompt = f"""
You are writing a Reddit COMMENT reply.

Company: {company_name}
Website: {company_website}
Description: {company_description}

Subreddit: {subreddit}

Post title:
{title}

Post body:
{body}

Commenter persona ID: {persona_id}
Role: {role}

Comment template/instructions:
{template}

Task:
Write ONE realistic Reddit comment that matches the role and template.
- Sound like a normal Reddit user
- No marketing tone, no links
- 2–6 sentences
""".strip()

    resp = client.responses.create(
        model="gpt-4.1-mini",
        input=prompt,
    )

    text = resp.output_text.strip()
    return text



def generate_post_text(
    post: Dict,
    company_name: str,
    company_description: str,
    company_website: str,
) -> Tuple[str, str]:
    
    client = _get_client()

    title_template = post.get("title_template", "")
    body_template = post.get("body_template", "")
    subreddit = post.get("subreddit", "")
    day = post.get("day", "")
    persona_id = post.get("poster_persona_id", "")
    keyword_ids = post.get("keyword_ids") or []
    keyword_str = ", ".join(keyword_ids)

   
    prompt = f"""
You are an expert Reddit copywriter.

Company: {company_name}
Website: {company_website}
Description: {company_description}

Subreddit: {subreddit}
Planned day: {day}
Persona ID: {persona_id}
Keyword IDs: {keyword_str}

Template title: {title_template!r}
Template body: {body_template!r}

Task:
1. Generate a concrete Reddit post TITLE that fits the subreddit and intent implied by the template.
2. Generate a BODY that feels like a real Reddit post (1-3 short paragraphs), neutral, non-salesy, no links.

Return the result in this exact format:
TITLE: <one-line title>
BODY:
<multiline body>
""".strip()

    response = client.responses.create(
        model="gpt-4.1-mini",  
        input=prompt,
    )

    raw: str = response.output_text 
    title = title_template or ""
    body = body_template or ""

    lines = raw.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("TITLE:"):
            title = line[len("TITLE:") :].strip()
        if line.startswith("BODY:"):
            body = "\n".join(l.strip() for l in lines[i + 1 :]).strip()
            break

    if not title:
        title = title_template
    if not body:
        body = body_template

    return title, body
