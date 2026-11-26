# Research protocol (provisional)

Question: Does adding chemical sensitivity supervision and physical residuals improve the sign and magnitude of ozone emission responses relative to concentration-only operators?

Reference: AtChem2 with a documented MCM subset, including emissions, photolysis, background exchange, deposition and boundary-layer entrainment. Use consistent concentration units and account for time-dependent air density. Validate numerical tolerance and finite-difference sensitivity convergence before generating training data.

Define alpha_NOx and alpha_VOC as dimensionless multipliers of a fixed speciated emission inventory. For dC/dt=F(C,t,alpha), solve dS/dt=F_C S+F_alpha, with S(0)=0 only when initial concentrations are independent of alpha. Alternatively use central finite differences with step refinement.

Compare data-only DeepONet, physics-informed DeepONet, derivative-enhanced DeepONet and combined method with matched capacity and training budgets. Hold out entire meteorological episodes (not individual time points); group all emission perturbations of an episode together. Test extreme heat and unseen emission ranges separately. Use independent test data and multiple seeds.

Metrics: species-normalised RMSE, ozone MDA8 error, sensitivity MAE, sign accuracy outside a prespecified near-zero band, emission decision regret and end-to-end timing on matched hardware. Report training and reference data generation costs separately. Validate concentrations against independent monitoring observations; observations cannot directly validate counterfactual sensitivities. An urban box model cannot establish city-wide policy effectiveness without spatial validation.

Initial proposed dates: May–September 2022–2024. Final dates and station selection depend on data coverage. Confirm literature gap before making novelty claims.
