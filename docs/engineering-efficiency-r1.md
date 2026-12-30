# Engineering Efficiency Report R1

**Observation date:** December 30, 2026 (UTC)  
**Observation window:** October 2–December 30, 2026 (UTC; selected 90-day reporting window)  
**Source:** Founder-provided OpenAI Analytics screenshots  
**Development environment:** OpenHands, GPT-6 Luna, Layer-H

## Observed provider telemetry

| View and scope | Total tokens | Requests | Provider cache-hit rate | Cache read/write ratio |
|---|---:|---:|---:|---:|
| Project aggregate | 930,263,153 | 15,937 | 95.11% | 19.50 |
| GPT-6 Luna; founder-user filter; default cache-detail tier | 493,912,043 | 4,450 | 96.67% | 29.08 |

The values above are provider-dashboard observations, including the cache rates and ratios as reported. They are not independently recalculated measurements. The aggregate dashboard view also showed 877,112,521 cache-read tokens, 44,983,441 30-minute cache-write tokens, zero 12-hour cache-write tokens, and 136,668 uncached input tokens. The filtered GPT-6 Luna view showed 472,810,879 cache-read tokens, 16,257,586 30-minute cache-write tokens, zero 12-hour cache-write tokens, and 31,691 uncached input tokens.

## Scope and limits

The project aggregate is not evidence that all activity belongs to Layer-H. The model-specific view is filtered to the founder user and default cache-detail tier; it does not establish continuous GPT-6 Luna execution throughout the full observation window. Development-environment context does not prove attribution to a particular product, model, or workflow.

These are observed telemetry, not a causal benchmark. They do not show that Layer-H caused provider prompt-cache activity, reduced execution time or cost, or will produce customer savings. A provider cache-hit rate is not an equivalent percentage of cost savings. Provider prompt caching is distinct from Layer-H local task-state reuse and from measured execution savings; each requires separate evidence. No project spending or model-specific spend is disclosed or inferred.

## Evidence needed for comparison

A future comparison would require a defined baseline and treatment; matched or randomized representative tasks; fixed, recorded provider, model, and cache settings; repetitions; same-period usage, cache, compute, duration, quality, failure/rework, and properly scoped cost measures; reproducible raw evidence; controls for task mix, prompts, cache state, retries, concurrency, and model changes; and a predefined analysis with uncertainty reporting. These observations alone do not establish benchmark performance or general customer outcomes.
