/**
 * Condition catalog backed by every normalized guidance JSON under
 * src/data/guidance. Files are merged and de-duplicated before adaptation.
 * NIH identities come from the committed sidecar (no live NIH at build time).
 */
import {
  adaptGuidanceFiles,
  applyNihConditionMap,
  applyParsedConditions,
  searchAdaptedConditions,
  type Condition,
  type NihConditionMapFile,
  type NormalizedGuidanceFile,
  type ParsedConditionsFile,
} from "@content/index";
import nihConditionMap from "@guidance/nih_condition_map.json";
// Generated from the parsed AME Guide by scripts/build-parsed-conditions.ts (#56).
import parsedConditions from "@guidance/parsed_conditions.json";
import freqCondArray from "@guidance/freq_conditions.json";
// Hand-edited: old condition id -> new id, for ?condition= links to removed/renamed pages.
import conditionRedirects from "@guidance/condition_redirects.json";
// Written by ParsePDFChuckes/1_parser/update_guide.py: pages whose guide heading disappeared.
import removedConditions from "@guidance/removed_conditions.json";

export type { Condition } from '@content/types';

const guidanceModules = import.meta.glob('@guidance/*.normalized.json', {
  eager: true,
  import: 'default',
}) as Record<string, NormalizedGuidanceFile>;

const guidanceFiles = Object.keys(guidanceModules)
  .sort()
  .map((path) => guidanceModules[path]);

// Parsed AME Guide content replaces/extends the adapted records; NIH identity is keyed by id, so it is applied last.
// REVIEW: the layering order here is right (parsed content, then NIH by id). Cost to keep in
// mind: parsed_conditions.json (~1.2 MB) AND the normalized guidance files (~1.4 MB) are both
// bundled, and adaptGuidanceFiles() runs on every page load just so 149 of its results can be
// overwritten. Once the parsed data is trusted, build the final merged catalog in
// build-parsed-conditions.ts and import only that.
const allConditions: Condition[] = applyNihConditionMap(
  applyParsedConditions(
    adaptGuidanceFiles(guidanceFiles),
    parsedConditions as unknown as ParsedConditionsFile,
  ),
  nihConditionMap as NihConditionMapFile,
);

export interface RemovedConditionNotice {
  name: string;
  guideHeadingId: string;
  lastInGuide: string | null;
  removedInGuide: string;
}

const removedById: Record<string, RemovedConditionNotice> = (
  removedConditions as { conditions: Record<string, RemovedConditionNotice> }
).conditions;

const redirects: Record<string, string> = (conditionRedirects as { redirects: Record<string, string> })
  .redirects;

/** Conditions listed in browse and search (pages removed from the FAA guide are left out). */
export const conditions: Condition[] = allConditions.filter((condition) => !removedById[condition.id]);

/** Follow old id -> new id redirects (stops on a loop instead of hanging). */
export function followRedirects(map: Record<string, string>, id: string): string {
  const seen = new Set<string>();
  let current = id;
  while (Object.prototype.hasOwnProperty.call(map, current) && !seen.has(current)) {
    seen.add(current);
    current = map[current];
  }
  return current;
}

/** The id to show for a ?condition=<id> link, after redirects for removed/renamed pages. */
export function resolveConditionId(id: string): string {
  return followRedirects(redirects, id);
}

/** Set when the condition's FAA guide section was removed; the page shows a notice instead. */
export function getRemovedNotice(id: string): RemovedConditionNotice | undefined {
  return removedById[id];
}

export const categories = [
  ...new Set(
    conditions
      .map((condition) => condition.category)
      .filter((category) => category && category !== 'General'),
  ),
].sort();

export function getConditionById(id: string): Condition | undefined {
  return allConditions.find((condition) => condition.id === id);
}

export function searchConditions(
  query: string,
  expandedTerms: string[] = [],
): Condition[] {
  const q = query.trim();
  if (!q) return [];
  return searchAdaptedConditions(conditions, q, expandedTerms);
}

// check if some element in freq_conditions.json array appears as substring in condition's name
// i.e. 'adhd' <=> 'Attention-deficit/hyperactivity Disorder (adhd)* And/or Use of Adhd Medications'
export function isFreqCondition(conditionName: string): true | false {
  let lowerConditionName = conditionName.toLowerCase();
  return freqCondArray.some((freqCond) => {
    return lowerConditionName.includes(freqCond);
  });
}
// function used to display frequent condition count in Browse.tsx
export function frequentConditionCount(): number {
  let frequentConditions = conditions.filter((condition) => {
    return isFreqCondition(condition.name);
  });
  return frequentConditions.length;
}
