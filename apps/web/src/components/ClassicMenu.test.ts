import { describe, expect, it } from "vitest";
import { CLASSIC_MENUS } from "./ClassicMenu";

describe("classic menus", () => {
  it("offer every built-in node exactly once", () => {
    const manifests = Object.keys(
      import.meta.glob("../../../../toolboxes/*/nodes/*/node.yaml", { query: "?raw" }),
    );
    const builtIn = manifests.map((p) => {
      const [, tb, node] = /toolboxes\/([^/]+)\/nodes\/([^/]+)\//.exec(p) ?? [];
      return `${tb}.${node}`;
    });
    expect(builtIn.length).toBeGreaterThan(40);
    const listed = CLASSIC_MENUS.flatMap((m) => m.groups.flatMap((g) => g.nodes));
    expect(new Set(listed).size).toBe(listed.length);
    expect([...listed].sort()).toEqual([...builtIn].sort());
  });
});
