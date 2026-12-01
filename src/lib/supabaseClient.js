import { createClient } from '@supabase/supabase-js';

const supabaseUrl = import.meta.env?.VITE_SUPABASE_URL;
const supabasePublishableKey = import.meta.env?.VITE_SUPABASE_PUBLISHABLE_KEY;

export const isSupabaseConfigured = Boolean(supabaseUrl && supabasePublishableKey);

export const supabase = isSupabaseConfigured
  ? createClient(supabaseUrl, supabasePublishableKey)
  : null;

/**
 * Verifies connectivity to Supabase using auth.getSession() without exposing credentials.
 */
export async function testSupabaseConnection() {
  if (!supabase) {
    return {
      ok: false,
      error: 'Missing VITE_SUPABASE_URL or VITE_SUPABASE_PUBLISHABLE_KEY in root .env'
    };
  }

  const { data, error } = await supabase.auth.getSession();
  if (error) {
    return { ok: false, error: error.message };
  }
  return {
    ok: true,
    hasSession: Boolean(data?.session)
  };
}
