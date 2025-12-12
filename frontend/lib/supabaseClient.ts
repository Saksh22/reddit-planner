import { SupabaseClient } from "@supabase/supabase-js";

export const createSupabaseClient = (): SupabaseClient | null => {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    // Supabase not configured; frontend will silently skip persistence.
    return null;
  }

  return null;
};
