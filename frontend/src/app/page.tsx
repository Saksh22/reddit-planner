"use client";

import React, {
  FormEvent,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { SupabaseClient } from "@supabase/supabase-js";
import { createSupabaseClient } from "../../lib/supabaseClient";

type Persona = {
  id: string;
  name: string;
  description: string;
  max_posts_per_week: number;
  max_comments_per_week: number;
};

type Query = {
  id: string;
  text: string;
  priority: number;
};

type CommentPlan = {
  persona_id: string;
  role: string;
  template: string;
  llm_text?: string;
};

type Post = {
  post_id: string;
  day: string;
  subreddit: string;
  poster_persona_id: string;
  keyword_ids: string[];
  title_template: string;
  comment_plans: CommentPlan[];
  llm_title?: string;
  llm_body?: string;
};

type PlanResponse = {
  start_date: string;
  end_date: string;
  posts: Post[];
};

type StoredPlan = {
  id: string;
  created_at: string;
  start_date: string;
  company_name: string;
};

const apiBase =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

const defaultPersonas: Persona[] = [
  {
    id: "p1",
    name: "OpsManager",
    description: "Ops manager overwhelmed with slides.",
    max_posts_per_week: 5,
    max_comments_per_week: 15,
  },
  {
    id: "p2",
    name: "ConsultantPro",
    description: "Consultant obsessed with decks.",
    max_posts_per_week: 5,
    max_comments_per_week: 15,
  },
  {
    id: "p3",
    name: "FounderPitch",
    description: "Founder constantly pitching.",
    max_posts_per_week: 5,
    max_comments_per_week: 15,
  },
];

const defaultQueries: Query[] = [
  { id: "q1", text: "best AI presentation maker", priority: 3 },
  { id: "q2", text: "automate slide creation", priority: 2 },
  { id: "q3", text: "consulting slide deck templates", priority: 1 },
];

export default function HomePage() {
  const [companyName, setCompanyName] = useState("Slideforge");
  const [companyDescription, setCompanyDescription] = useState(
    "AI-powered presentation tooling."
  );
  const [companyWebsite, setCompanyWebsite] = useState(
    "https://slideforge.ai"
  );
  const [subreddits, setSubreddits] = useState(
    "r/PowerPoint,r/consulting,r/presentations"
  );
  const [postsPerWeek, setPostsPerWeek] = useState(5);
  const [startDate, setStartDate] = useState("2025-01-06");
  const [maxPostsPerSubreddit, setMaxPostsPerSubreddit] = useState(3);
  const [commentsPerPost, setCommentsPerPost] = useState(2);
  const [useLLM, setUseLLM] = useState(false);


  const [personas, setPersonas] = useState<Persona[]>(defaultPersonas);
  const [queries, setQueries] = useState<Query[]>(defaultQueries);

  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const [storedPlans, setStoredPlans] = useState<StoredPlan[]>([]);
  const supabaseRef = useRef<SupabaseClient | null>(null);

  // create Supabase client once (if env is configured)
  useEffect(() => {
    supabaseRef.current = createSupabaseClient();
    const client = supabaseRef.current;
    if (!client) return;

    const load = async () => {
      const { data, error } = await client
        .from("plans")
        .select("id, created_at, start_date, company_name")
        .order("created_at", { ascending: false })
        .limit(5);
      if (!error && data) {
        setStoredPlans(data as StoredPlan[]);
      }
    };

    void load();
  }, []);

  const personaNameById = useMemo(() => {
    const map: Record<string, string> = {};
    personas.forEach((p) => {
      map[p.id] = p.name;
    });
    return map;
  }, [personas]);

  const queryTextById = useMemo(() => {
    const map: Record<string, string> = {};
    queries.forEach((q) => {
      map[q.id] = q.text;
    });
    return map;
  }, [queries]);

  const handleAddPersona = () => {
    setPersonas((prev) => [
      ...prev,
      {
        id: `p${prev.length + 1}`,
        name: "",
        description: "",
        max_posts_per_week: 5,
        max_comments_per_week: 15,
      },
    ]);
  };

  const handleRemovePersona = (index: number) => {
    setPersonas((prev) => prev.filter((_, i) => i !== index));
  };

  const handleAddQuery = () => {
    setQueries((prev) => [
      ...prev,
      { id: `q${prev.length + 1}`, text: "", priority: 1 },
    ]);
  };

  const handleRemoveQuery = (index: number) => {
    setQueries((prev) => prev.filter((_, i) => i !== index));
  };

  const savePlanToSupabase = async (
    data: PlanResponse,
    companyNameClean: string
  ) => {
    const client = supabaseRef.current;
    if (!client) return; // Supabase not configured

    try {
      await client.from("plans").insert({
        start_date: data.start_date,
        company_name: companyNameClean,
        plan: data,
      });
      // reload recent list
      const { data: recent, error } = await client
        .from("plans")
        .select("id, created_at, start_date, company_name")
        .order("created_at", { ascending: false })
        .limit(5);
      if (!error && recent) {
        setStoredPlans(recent as StoredPlan[]);
      }
    } catch {
      // ignore; persistence is best-effort
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    setPlan(null);

    try {
      const cleanPersonas = personas
        .filter((p) => p.id.trim() && p.name.trim())
        .map((p) => ({
          ...p,
          id: p.id.trim(),
          name: p.name.trim(),
          description: p.description.trim(),
        }));

      if (!cleanPersonas.length) {
        throw new Error("At least one persona with id and name is required");
      }

      const cleanQueries = queries
        .filter((q) => q.id.trim() && q.text.trim())
        .map((q) => ({
          ...q,
          id: q.id.trim(),
          text: q.text.trim(),
          priority: Number(q.priority) || 1,
        }));

      if (!cleanQueries.length) {
        throw new Error("At least one query with id and text is required");
      }

      const subs = subreddits
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

      if (!subs.length) {
        throw new Error("At least one subreddit is required");
      }

      if (!startDate) {
        throw new Error("Start date is required");
      }

      const payload = {
        company: {
          name: companyName.trim(),
          description: companyDescription.trim(),
          website: companyWebsite.trim(),
          subreddits: subs,
          posts_per_week: postsPerWeek,
        },
        personas: cleanPersonas,
        queries: cleanQueries,
        start_date: startDate,
        max_posts_per_subreddit_per_week: maxPostsPerSubreddit,
        comments_per_post: commentsPerPost,
        use_llm: useLLM, 
      };

      const res = await fetch(`${apiBase}/plan-week`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        let message = "Request failed";
        try {
          const err = await res.json();
          if (err && err.detail) message = err.detail;
          else message = JSON.stringify(err);
        } catch {
          const text = await res.text();
          if (text) message = text;
        }
        throw new Error(message);
      }

      const data: PlanResponse = await res.json();
      setPlan(data);
      await savePlanToSupabase(data, companyName.trim());
    } catch (err: unknown) {
  if (err instanceof Error) {
    setError(err.message);
  } else {
    setError(String(err));
  }
} finally {
      setLoading(false);
    }
  };

  return (
    <main>
      <h1>Reddit Content Planner</h1>
      <p className="subtitle">
        Next.js frontend talking to a FastAPI planning engine, with personas,
        queries, and a weekly Reddit content calendar.
      </p>

      <form onSubmit={handleSubmit}>
        {/* Company card */}
        <div className="card">
          <div className="card-header">
            <h2>Company</h2>
            <span>Basic configuration</span>
          </div>
          <div className="grid-2">
            <div>
              <label>
                Company name
                <input
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                />
              </label>
              <label>
                Description
                <textarea
                  value={companyDescription}
                  onChange={(e) => setCompanyDescription(e.target.value)}
                />
              </label>
            </div>
            <div>
              <label>
                Website
                <input
                  value={companyWebsite}
                  onChange={(e) => setCompanyWebsite(e.target.value)}
                />
              </label>
              <label>
                Subreddits (comma-separated)
                <input
                  value={subreddits}
                  onChange={(e) => setSubreddits(e.target.value)}
                />
              </label>
              <label>
                Posts per week
                <input
                  type="number"
                  min={1}
                  value={postsPerWeek}
                  onChange={(e) => setPostsPerWeek(Number(e.target.value))}
                />
              </label>
            </div>
          </div>
        </div>

        {/* Personas card */}
        <div className="card">
          <div className="card-header">
            <h2>Personas</h2>
            <span>Accounts we control</span>
          </div>
          <table>
            <thead>
              <tr>
                <th>Persona ID</th>
                <th>Name</th>
                <th>Description</th>
                <th>Max posts/week</th>
                <th>Max comments/week</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {personas.map((p, idx) => (
                <tr key={idx}>
                  <td>
                    <input
                      value={p.id}
                      onChange={(e) => {
                        const v = e.target.value;
                        setPersonas((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, id: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      value={p.name}
                      onChange={(e) => {
                        const v = e.target.value;
                        setPersonas((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, name: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      value={p.description}
                      onChange={(e) => {
                        const v = e.target.value;
                        setPersonas((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, description: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      value={p.max_posts_per_week}
                      onChange={(e) => {
                        const v = Number(e.target.value) || 0;
                        setPersonas((prev) =>
                          prev.map((row, i) =>
                            i === idx
                              ? { ...row, max_posts_per_week: v }
                              : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={0}
                      value={p.max_comments_per_week}
                      onChange={(e) => {
                        const v = Number(e.target.value) || 0;
                        setPersonas((prev) =>
                          prev.map((row, i) =>
                            i === idx
                              ? { ...row, max_comments_per_week: v }
                              : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="secondary inline-btn"
                      onClick={() => handleRemovePersona(idx)}
                    >
                      X
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button
            type="button"
            className="secondary"
            onClick={handleAddPersona}
          >
            Add persona
          </button>
        </div>

        {/* Queries card */}
        <div className="card">
          <div className="card-header">
            <h2>Queries / Keywords</h2>
            <span>Targets you want threads for</span>
          </div>
          <table>
            <thead>
              <tr>
                <th>Query ID</th>
                <th>Query text</th>
                <th>Priority</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {queries.map((q, idx) => (
                <tr key={idx}>
                  <td>
                    <input
                      value={q.id}
                      onChange={(e) => {
                        const v = e.target.value;
                        setQueries((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, id: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      value={q.text}
                      onChange={(e) => {
                        const v = e.target.value;
                        setQueries((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, text: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <input
                      type="number"
                      min={1}
                      value={q.priority}
                      onChange={(e) => {
                        const v = Number(e.target.value) || 1;
                        setQueries((prev) =>
                          prev.map((row, i) =>
                            i === idx ? { ...row, priority: v } : row
                          )
                        );
                      }}
                    />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="secondary inline-btn"
                      onClick={() => handleRemoveQuery(idx)}
                    >
                      X
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <button
            type="button"
            className="secondary"
            onClick={handleAddQuery}
          >
            Add query
          </button>
        </div>

        {/* Planning options */}
        <div className="card">
          <div className="card-header">
            <h2>Planning options</h2>
            <span>Week window & constraints</span>
          </div>
          <div className="grid-2">
            <div>
              <label>
                Week start date
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                />
              </label>
              <label>
                Max posts per subreddit per week
                <input
                  type="number"
                  min={1}
                  value={maxPostsPerSubreddit}
                  onChange={(e) =>
                    setMaxPostsPerSubreddit(Number(e.target.value))
                  }
                />
              </label>
            </div>
            <div>
              <label>
                Comments per post
                <input
                  type="number"
                  min={0}
                  value={commentsPerPost}
                  onChange={(e) =>
                    setCommentsPerPost(Number(e.target.value))
                  }
                />
              </label>
            </div>
            
            <div style={{ display: "flex", justifyContent: "flex-start" }}>
  <label className="flex items-center">
    <input type="checkbox" checked={useLLM} onChange={e => setUseLLM(e.target.checked)} />
    <span>Check this to generate sample titles & bodies with LLM</span>
  </label>
</div>


            
  
          </div>

          <button type="submit" disabled={loading}>
            {loading ? "Generating..." : "Generate calendar"}
          </button>
          {error && <div className="error">{error}</div>}
        </div>
      </form>

      {/* Results: Planned Posts */}
      {plan && (
        <>
          <div className="card">
            <div className="card-header">
              <h2>Planned Posts</h2>
              <span>High-level view of the week</span>
            </div>
            <div className="summary-bar">
              <div className="summary-item">
                <strong>{plan.posts.length}</strong> posts planned
              </div>
              {plan.posts.length > 0 && (
                <>
                  <div className="summary-item">
                    From <strong>{plan.start_date}</strong> to{" "}
                    <strong>{plan.end_date}</strong>
                  </div>
                  <div className="summary-item">
                    <strong>
                      {
                        new Set(
                          plan.posts.map((p) => p.subreddit)
                        ).size
                      }
                    </strong>{" "}
                    subreddits
                  </div>
                  <div className="summary-item">
                    <strong>
                      {
                        new Set(
                          plan.posts.map((p) => p.poster_persona_id)
                        ).size
                      }
                    </strong>{" "}
                    poster personas
                  </div>
                </>
              )}
            </div>
            <table>
              <thead>
                <tr>
                  <th>Post ID</th>
                  <th>Day</th>
                  <th>Subreddit</th>
                  <th>Poster Persona</th>
                  <th>Keywords</th>
                  <th>Title Template</th>
                </tr>
              </thead>
              <tbody>
                {plan.posts.map((p) => {
                  const personaName =
                    personaNameById[p.poster_persona_id] ||
                    p.poster_persona_id;
                  const keywordBadges = (p.keyword_ids || []).map(
                    (id) => {
                      const label = queryTextById[id] || id;
                      return (
                        <span
                          className="badge keyword"
                          key={id}
                        >
                          {label}
                        </span>
                      );
                    }
                  );
                  const title = p.llm_title?.trim() ? p.llm_title : p.title_template;


                  return (
                    <tr key={p.post_id}>
                      <td>{p.post_id}</td>
                      <td>{p.day}</td>
                      <td>
                        <span className="badge subreddit">
                          {p.subreddit}
                        </span>
                      </td>
                      <td>
                        <span className="badge persona">
                          {personaName}
                        </span>
                      </td>
                      <td>{keywordBadges}</td>
                      <td>{title}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Planned Comments */}
          <div className="card">
            <div className="card-header">
              <h2>Planned Comments</h2>
              <span>Who replies, and how</span>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Comment ID</th>
                  <th>Post ID</th>
                  <th>Parent Comment ID</th>
                  <th>Persona</th>
                  <th>Role</th>
                  <th>Template</th>
                </tr>
              </thead>
              <tbody>
                {plan.posts.flatMap((p, postIdx) => {
                  const commentPlans = p.comment_plans || [];
                  let topCommentId: string | null = null;
                  return commentPlans.map((c, idx) => {
                    const commentId = `C${postIdx + 1}-${idx + 1}`;
                    let parentId: string | null = null;
                    if (idx === 0) {
                      topCommentId = commentId;
                    } else {
                      parentId = topCommentId;
                    }
                    const personaName =
                      personaNameById[c.persona_id] || c.persona_id;

                    return (
                      <tr key={commentId}>
                        <td>{commentId}</td>
                        <td>{p.post_id}</td>
                        <td>{parentId ?? ""}</td>
                        <td>
                          <span className="badge persona">
                            {personaName}
                          </span>
                        </td>
                        <td>{c.role}</td>
                        <td>{c.llm_text?.trim() ? c.llm_text : c.template}</td>
                      </tr>
                    );
                  });
                })}
              </tbody>
            </table>
          </div>

          {/* Recent Supabase plans (if any) */}
          {storedPlans.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h2>Recent Saved Plans (Supabase)</h2>
                <span>Last 5 runs</span>
              </div>
              <table>
                <thead>
                  <tr>
                    <th>Created</th>
                    <th>Start Date</th>
                    <th>Company</th>
                  </tr>
                </thead>
                <tbody>
                  {storedPlans.map((sp) => (
                    <tr key={sp.id}>
                      <td>
                        {new Date(
                          sp.created_at
                        ).toLocaleString()}
                      </td>
                      <td>{sp.start_date}</td>
                      <td>{sp.company_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </main>
  );
}
