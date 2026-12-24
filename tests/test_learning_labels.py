"""Compatibility tests for the extracted historical-label module."""

import crypto_trader.learning_application as learning_application
import crypto_trader.learning_labels as learning_labels


def test_learning_application_reexports_historical_label_contracts() -> None:
    assert learning_application.HistoricalOutcomeLabeler is learning_labels.HistoricalOutcomeLabeler
    assert learning_application.OutcomeLabel is learning_labels.OutcomeLabel
    assert learning_application.LabelledTrainingExample is learning_labels.LabelledTrainingExample
    assert learning_application.LearningApplicationError is learning_labels.LearningApplicationError
    assert learning_application.InvalidTrainingDataError is learning_labels.InvalidTrainingDataError
    assert (
        learning_application.InsufficientLiveCandleHistoryError
        is learning_labels.InsufficientLiveCandleHistoryError
    )
    assert (
        learning_application.IncompleteOutcomeWindowError
        is learning_labels.IncompleteOutcomeWindowError
    )
    assert (
        learning_application.InvalidEvaluationDataError
        is learning_labels.InvalidEvaluationDataError
    )
    assert learning_application._has_partial_candles is learning_labels._has_partial_candles
    assert (
        learning_application._DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
        == learning_labels._DEFAULT_SURGE_LABEL_CONFIGURATION_FINGERPRINT
    )
