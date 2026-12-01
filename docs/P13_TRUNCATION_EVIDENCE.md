# P13 — Evidencia de truncamiento real (F-03A)

Prueba obligatoria del criterio de aceptación 12 de F-03A: truncamiento real a través de Ollama + adaptador + pipeline, sin mocks, con `num_predict` deliberadamente reducido.

> **Nota de re-ejecución (rc.6):** el 2026-11-28 se repitió P13 sobre la fuente
> `1.0.3-rc.6` (`PA_RUN_REAL_OLLAMA=1`, `pytest test_p13_real_ollama_truncation`):
> 1 passed. La captura de abajo se conserva de la ejecución sobre `1.0.3-rc.5`
> porque la ruta de finalización (F-03A) no cambió entre rc.5 y rc.6.

```
{
  "captured_at": "2026-11-28T21:39:22.953830+00:00",
  "candidate": "1.0.3-rc.5",
  "ollama_version": "ollama version is 0.9.6\nWarning: client version is 0.30.10",
  "model": "qwen2.5:0.5b",
  "model_digest": "a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67",
  "num_predict": 1,
  "temperature": 0.0,
  "prompt": "Write at least 300 words about the history of the Roman Empire.",
  "execution": "single pipeline run (no separate adapter call)",
  "adapter_raw": {
    "raw_text": "Certainly",
    "error": null,
    "completion": {
      "completed": false,
      "reason": "length",
      "provider_reason": "length",
      "signal_present": true
    },
    "token_usage": {
      "prompt": 132,
      "completion": 1,
      "total": 133
    }
  },
  "sanitized": {
    "clean_text": "Certainly",
    "metadata": {
      "think_tags_removed": 0,
      "pii_redacted": false,
      "redacted_types": [],
      "sections_masked": []
    }
  },
  "reject": {
    "candidate": "Certainly",
    "reason": "Incomplete generation (finish reason: length)",
    "output_autofix_ran": false
  },
  "pipeline": {
    "success_gate_passed": false,
    "reason": "Incomplete generation (finish reason: length)",
    "integrity_signature": null,
    "completion": {
      "completed": false,
      "reason": "length",
      "provider_reason": "length",
      "signal_present": true
    },
    "partial_candidate_length": 9,
    "partial_candidate": "Certainly"
  },
  "test_reference": "backend/tests/test_pipeline_contracts.py::test_p13_real_ollama_truncation (opt-in PA_RUN_REAL_OLLAMA=1)",
  "traceability_note": "adapter_raw, sanitized and reject.candidate all originate from the SAME pipeline execution. The output-stage AutoFix did NOT run (completion gate fires before it); only the input-stage AutoFix (before generation) ran, which is expected. The rejected candidate equals the sanitized text."
}
```

## Lectura

- `adapter_raw` = respuesta cruda del adaptador Ollama.
- `sanitized` = salida de `mask.sanitize` (saneamiento posterior).
- `reject.candidate` = texto entregado a `_reject` (igual al saneado, porque AutoFix no se ejecutó: la puerta de finalización se cierra antes).
- `pipeline.partial_candidate` = candidato conservado en el resultado soft-fail (diagnóstico).
- `integrity_signature` es `null`: un resultado incompleto nunca se firma.
- `success_gate_passed` es `false`: la puerta de finalización se ejecuta antes de AutoFix/gobernanza.
- Todos los campos anteriores provienen de **una única ejecución** del pipeline (sin llamada separada al adaptador).
