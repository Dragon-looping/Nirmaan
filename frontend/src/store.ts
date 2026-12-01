import { create } from "zustand";
import { persist } from "zustand/middleware";
import { examples, type Project } from "./model";
export type Draft = {
  name: string;
  idea: string;
  mode: "text" | "pdf";
  team: string;
  skills: string;
  hours: string;
  experience: string;
  stack: string;
  projectId: string;
  filename: string;
};
export const blankDraft: Draft = {
  name: "",
  idea: "",
  mode: "text",
  team: "3",
  skills: "",
  hours: "24",
  experience: "Intermediate",
  stack: "",
  projectId: "",
  filename: "",
};
type State = {
  projects: Project[];
  draft: Draft;
  editDraft: (values: Partial<Draft>) => void;
  upsert: (p: Project) => void;
  update: (id: string, patch: Partial<Project>) => void;
  remove: (id: string) => void;
};
export const useDesk = create<State>()(
  persist(
    (set) => ({
      projects: examples(),
      draft: blankDraft,
      editDraft: (values) => set((s) => ({ draft: { ...s.draft, ...values } })),
      upsert: (p) =>
        set((s) => ({
          projects: [...s.projects.filter((v) => v.id !== p.id), p],
        })),
      update: (id, patch) =>
        set((s) => ({
          projects: s.projects.map((p) =>
            p.id === id
              ? { ...p, ...patch, updated: new Date().toISOString() }
              : p,
          ),
        })),
      remove: (id) =>
        set((s) => ({
          projects: s.projects.filter((p) => p.id !== id),
          draft:
            s.draft.projectId === id ? { ...s.draft, projectId: "" } : s.draft,
        })),
    }),
    { name: "nirmaan.desk.v1" },
  ),
);
