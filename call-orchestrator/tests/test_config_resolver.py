import asyncio
import unittest

from clients.stt.types import TranscriptionContext

from sessions.config import CallConfig

from sessions.resolver import (
    DefaultCallConfigResolver,
    InMemoryCallConfigResolver,
    CallConfigNotFoundError,
)


class TestCallConfigResolver(
    unittest.IsolatedAsyncioTestCase
):

    def setUp(self):

        self.restaurant_config = CallConfig(
            business_id="restaurant_001",
            transcription_context=TranscriptionContext(
                business_name="The Italian Kitchen",
                domain_description="Restaurant food ordering.",
                vocabulary=(
                    "Margherita Pizza",
                    "Tiramisu",
                    "Bruschetta",
                ),
            ),
        )

        self.healthcare_config = CallConfig(
            business_id="healthcare_001",
            transcription_context=TranscriptionContext(
                business_name="Apollo Clinic",
                domain_description="Medical appointment booking.",
                vocabulary=(
                    "Dr. Mehta",
                    "Cardiology",
                    "Dermatology",
                ),
            ),
        )

        self.resolver = InMemoryCallConfigResolver()

    async def test_default_configuration(self):

        resolver = DefaultCallConfigResolver()

        config = await resolver.resolve("default-call")

        self.assertEqual(config.business_id, "")

        self.assertIsNone(
            config.transcription_context
        )

    async def test_register_and_resolve(self):

        self.resolver.register(
            "restaurant-call",
            self.restaurant_config,
        )

        config = await self.resolver.resolve(
            "restaurant-call"
        )

        self.assertEqual(
            config,
            self.restaurant_config,
        )

    async def test_unknown_call(self):

        with self.assertRaises(
            CallConfigNotFoundError
        ):

            await self.resolver.resolve(
                "unknown-call"
            )

    async def test_duplicate_registration(self):

        self.resolver.register(
            "restaurant-call",
            self.restaurant_config,
        )

        with self.assertRaises(ValueError):

            self.resolver.register(
                "restaurant-call",
                self.healthcare_config,
            )

        config = await self.resolver.resolve(
            "restaurant-call"
        )

        self.assertEqual(
            config,
            self.restaurant_config,
        )

    async def test_empty_call_identifier(self):

        with self.assertRaises(ValueError):

            self.resolver.register(
                "",
                self.restaurant_config,
            )

    async def test_unregister(self):

        self.resolver.register(
            "restaurant-call",
            self.restaurant_config,
        )

        self.resolver.unregister(
            "restaurant-call"
        )

        with self.assertRaises(
            CallConfigNotFoundError
        ):

            await self.resolver.resolve(
                "restaurant-call"
            )

    async def test_concurrent_call_isolation(self):

        self.resolver.register(
            "restaurant-call",
            self.restaurant_config,
        )

        self.resolver.register(
            "healthcare-call",
            self.healthcare_config,
        )

        restaurant, healthcare = await asyncio.gather(
            self.resolver.resolve("restaurant-call"),
            self.resolver.resolve("healthcare-call"),
        )

        self.assertEqual(
            restaurant.business_id,
            "restaurant_001",
        )

        self.assertEqual(
            healthcare.business_id,
            "healthcare_001",
        )

        self.assertIn(
            "Margherita Pizza",
            restaurant.transcription_context.vocabulary,
        )

        self.assertNotIn(
            "Dr. Mehta",
            restaurant.transcription_context.vocabulary,
        )

        self.assertIn(
            "Dr. Mehta",
            healthcare.transcription_context.vocabulary,
        )

        self.assertNotIn(
            "Margherita Pizza",
            healthcare.transcription_context.vocabulary,
        )

    async def test_initial_configurations(self):

        resolver = InMemoryCallConfigResolver(
            configurations={
                "restaurant-call": self.restaurant_config,
                "healthcare-call": self.healthcare_config,
            }
        )

        self.assertEqual(
            await resolver.resolve("restaurant-call"),
            self.restaurant_config,
        )

        self.assertEqual(
            await resolver.resolve("healthcare-call"),
            self.healthcare_config,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)