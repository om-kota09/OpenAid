import { describe, expect, it } from "vitest";

import { fit, project } from "./OfficeMap";

describe("office map math", () => {
  it("projects with Web Mercator", () => {
    // Null Island sits in the middle of the world at every zoom.
    expect(project(0, 0, 0)).toEqual([128, 128]);
    const [x, y] = project(41.88, -87.63, 10); // Chicago, tile 262/380 at zoom 10
    expect(Math.floor(x / 256)).toBe(262);
    expect(Math.floor(y / 256)).toBe(380);
  });

  it("fits every point inside the box, zooming in no further than street level", () => {
    const one = fit([{ lat: 41.76, lon: -88.29, label: null }], 600, 320);
    expect(one.zoom).toBe(14);
    const points = [
      { lat: 41.76, lon: -88.29, label: null }, // Aurora
      { lat: 42.04, lon: -88.24, label: null }, // Elgin
      { lat: 41.54, lon: -88.04, label: null }, // Joliet
    ];
    const { zoom, left, top } = fit(points, 600, 320);
    for (const p of points) {
      const [x, y] = project(p.lat, p.lon, zoom);
      expect(x - left).toBeGreaterThan(0);
      expect(x - left).toBeLessThan(600);
      expect(y - top).toBeGreaterThan(0);
      expect(y - top).toBeLessThan(320);
    }
  });
});
