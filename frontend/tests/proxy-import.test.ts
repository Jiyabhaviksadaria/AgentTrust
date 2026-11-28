import { test, expect } from "vitest";
import { handleProxyRequest } from "../lib/proxy-handler";
test("can import proxy-handler", () => { expect(typeof handleProxyRequest).toBe("function"); });
