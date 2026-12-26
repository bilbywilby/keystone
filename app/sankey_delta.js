// Offline integer-cent EOB conservation helper (no floats).
// Purpose: show billed/allowed/paid/patient-resp math clearly for the offline app.
export function computeDeltaCents(billed, allowed, planPaid, patientResp) {
  for (const v of [billed, allowed, planPaid, patientResp]) {
    if (!Number.isInteger(v)) throw new Error("Expected integer cents");
  }
  return {
    disallowedCents: billed - allowed,
    unexplainedCents: allowed - (planPaid + patientResp),
  };
}
