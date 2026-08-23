from __future__ import annotations

import asyncio

from ..providers.base import BaseProvider


class FallbackHandler:
    def __init__(self, router: object) -> None:
        self._router = router

    async def try_with_fallback(
        self,
        model_id: str,
        action: str,
        **kwargs: object,
    ) -> tuple[object, str, bool, str | None]:
        from ..routing.router import Router

        router = self._router
        assert isinstance(router, Router)

        model_config, provider = router.resolve_model(model_id)

        fallback_chain = router.get_fallback_chain(model_id)
        fallback_timeout = router.get_fallback_timeout(model_id)

        models_to_try = [model_id] + fallback_chain
        last_error: Exception | None = None
        original_model = model_id

        for idx, current_model_id in enumerate(models_to_try):
            try:
                current_model_config, current_provider = router.resolve_model(current_model_id)

                timeout = fallback_timeout if fallback_timeout else current_provider.timeout

                if action == "complete":
                    result = await asyncio.wait_for(
                        current_provider.complete(**kwargs),
                        timeout=timeout,
                    )
                elif action == "stream":
                    result = current_provider.stream(**kwargs)
                elif action == "embed":
                    result = await asyncio.wait_for(
                        current_provider.embed(**kwargs),
                        timeout=timeout,
                    )
                else:
                    msg = f"Unknown action: {action}"
                    raise ValueError(msg)

                fallback_used = idx > 0
                return result, current_model_id, fallback_used, original_model if fallback_used else None

            except asyncio.TimeoutError:
                last_error = TimeoutError(f"Provider timed out for model '{current_model_id}'")
                continue
            except Exception as e:
                last_error = e
                continue

        msg = f"All models in fallback chain failed for '{model_id}'. Last error: {last_error}"
        raise RuntimeError(msg) from last_error