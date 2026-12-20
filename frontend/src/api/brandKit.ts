import { apiJson } from "./client";
import type { BrandVoiceProfile } from "../types";

export interface BrandKit {
  project_id: number;
  tone_of_voice: string;
  target_audience: string;
  core_values: string;
  forbidden_words: string[];
  best_examples: string;
  custom_instructions: string;
  voice_profile?: BrandVoiceProfile;
  updated_at: string | null;
}

export function getBrandKit(projectId: number): Promise<BrandKit> {
  return apiJson<BrandKit>(`/projects/${projectId}/brand-kit`);
}

export function saveBrandKit(projectId: number, kit: Partial<BrandKit>): Promise<BrandKit> {
  return apiJson<BrandKit>(`/projects/${projectId}/brand-kit`, {
    method: "PUT",
    body: JSON.stringify(kit),
  });
}

export function calibrateBrandVoice(
  projectId: number,
  payload: { sample_tweets: string[]; notes?: string },
): Promise<BrandKit> {
  return apiJson<BrandKit>(`/projects/${projectId}/brand-kit/calibrate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
