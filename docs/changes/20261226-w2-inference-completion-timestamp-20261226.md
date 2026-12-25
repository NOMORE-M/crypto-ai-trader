# W2 injected-clock inference completion timestamp
- **What:** add a runtime-only inference completion timestamp to prediction assessments.
- **Why:** model-supplied generated_at remains feature event time for the linear model.
- **Guard:** enforce PredictionConfig.maximum_inference_delay against injected-clock completion.
- **Submission:** reject a paper order timestamp earlier than inference completion.
- **Compatibility:** keep ModelForecast schema v2, generated_at and historical evaluation semantics unchanged.
- **Tests:** immediate, exact-boundary, over-bound, future-generated, order-ordering and historical-event-time cases.
- **Files:** W2 prediction/application modules, W2 tests, model signal contract and coordination.
- **Validation:** owner VMware --no-merge for this branch pending; no local test totals claimed.
- **Safety:** paper/synthetic only; no training, replay, owner data, OOS or live activity.
