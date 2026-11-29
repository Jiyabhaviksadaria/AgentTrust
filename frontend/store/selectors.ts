// selectors.ts - AgentTrust selection
export const selectIsAuthenticated = (state) => state.isAuthenticated || false;
export const selectAgents = (state) => state.agents || [];