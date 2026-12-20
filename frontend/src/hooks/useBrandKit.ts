import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { calibrateBrandVoice, getBrandKit, saveBrandKit } from "../api/brandKit";
import type { BrandKit } from "../api/brandKit";

export function useBrandKit(projectId: number) {
  return useQuery({
    queryKey: ["brand-kit", projectId],
    queryFn: () => getBrandKit(projectId),
  });
}

export function useSaveBrandKit(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (kit: Partial<BrandKit>) => saveBrandKit(projectId, kit),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["brand-kit", projectId] });
    },
  });
}

export function useCalibrateBrandVoice(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { sample_tweets: string[]; notes?: string }) =>
      calibrateBrandVoice(projectId, payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["brand-kit", projectId] });
    },
  });
}
