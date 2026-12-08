/**
 * Old ?condition=<id> links after an AME Guide update: the hand-edited redirect map
 * (condition_redirects.json) and pages whose guide section was removed
 * (removed_conditions.json, written by ParsePDFChuckes/1_parser/update_guide.py).
 */
import { describe, expect, it } from 'vitest';
import {
  conditions,
  followRedirects,
  getConditionById,
  getRemovedNotice,
  resolveConditionId,
} from './data/conditions';
import redirectFile from '@guidance/condition_redirects.json';
import removedFile from '@guidance/removed_conditions.json';

const redirects = (redirectFile as { redirects: Record<string, string> }).redirects;
const removed = (removedFile as { conditions: Record<string, { removedInGuide: string }> }).conditions;

describe('followRedirects', () => {
  it('follows a redirect and a chain of redirects', () => {
    expect(followRedirects({ a: 'b' }, 'a')).toBe('b');
    expect(followRedirects({ a: 'b', b: 'c' }, 'a')).toBe('c');
  });

  it('leaves ids without a redirect alone', () => {
    expect(followRedirects({ a: 'b' }, 'x')).toBe('x');
    expect(followRedirects({}, 'constructor')).toBe('constructor');
  });

  it('stops on a loop instead of hanging', () => {
    expect(['a', 'b']).toContain(followRedirects({ a: 'b', b: 'a' }, 'a'));
  });
});

describe('condition_redirects.json', () => {
  it.each(Object.entries(redirects))('%s → %s points at a condition page that exists', (from, to) => {
    const target = resolveConditionId(from);
    expect(target).not.toBe(from);
    expect(getConditionById(target), `redirect target ${to} not found`).toBeDefined();
    expect(getRemovedNotice(target), `redirect target ${to} was removed from the guide`).toBeUndefined();
  });

  it('does not redirect away from a condition page that is still in the guide', () => {
    // Pages removed from the guide may redirect (the redirect wins over the removal notice).
    for (const from of Object.keys(redirects)) {
      expect(conditions.some((c) => c.id === from), `${from} is still a live page`).toBe(false);
    }
  });
});

describe('removed_conditions.json', () => {
  it('names existing pages, which are hidden from browse and search', () => {
    for (const [id, entry] of Object.entries(removed)) {
      expect(getConditionById(id), id).toBeDefined();
      expect(conditions.some((c) => c.id === id), id).toBe(false);
      expect(entry.removedInGuide).toMatch(/^\d{2}\/\d{2}\/\d{4}$/);
    }
  });

  it('pages still in the guide have no removal notice', () => {
    for (const c of conditions) {
      expect(getRemovedNotice(c.id)).toBeUndefined();
    }
  });
});
