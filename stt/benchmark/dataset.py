from dataclasses import dataclass

from context.types import TranscriptionContext


@dataclass(frozen=True, slots=True)
class BenchmarkCase:

    case_id: str

    domain: str

    reference: str

    context: TranscriptionContext


RESTAURANT_CONTEXT = TranscriptionContext(
    business_name="The Italian Kitchen",
    domain_description=(
        "Italian restaurant food ordering."
    ),
    vocabulary=(
        "Margherita Pizza",
        "Penne Arrabbiata",
        "Bruschetta",
        "Gnocchi",
        "Tiramisu",
        "Focaccia",
        "Risotto",
        "Panna Cotta",
    ),
)


HEALTHCARE_CONTEXT = TranscriptionContext(
    business_name="Apollo Clinic",
    domain_description=(
        "Medical appointment booking and "
        "healthcare customer support."
    ),
    vocabulary=(
        "Dr. Mehta",
        "Endocrinology",
        "Dermatology",
        "Cardiology",
        "HbA1c",
        "Metformin",
        "Hypothyroidism",
        "Electrocardiogram",
    ),
)


BANKING_CONTEXT = TranscriptionContext(
    business_name="Vox Bank",
    domain_description=(
        "Banking customer support and "
        "financial transactions."
    ),
    vocabulary=(
        "NEFT",
        "RTGS",
        "IFSC",
        "IMPS",
        "Beneficiary",
        "Account Balance",
        "Overdraft",
        "KYC",
    ),
)


TECHNOLOGY_CONTEXT = TranscriptionContext(
    business_name="VoxFlow",
    domain_description=(
        "Real-time voice AI infrastructure "
        "and software engineering."
    ),
    vocabulary=(
        "VoxFlow",
        "Kubernetes",
        "PostgreSQL",
        "gRPC",
        "WebSocket",
        "Silero",
        "Whisper",
        "ONNX",
        "Redis",
        "Twilio",
    ),
)


BENCHMARK_CASES = (

    BenchmarkCase(
        case_id="restaurant_01",
        domain="restaurant",
        reference=(
            "I would like to order a Margherita Pizza "
            "and a plate of Penne Arrabbiata."
        ),
        context=RESTAURANT_CONTEXT,
    ),

    BenchmarkCase(
        case_id="restaurant_02",
        domain="restaurant",
        reference=(
            "Do you have Bruschetta, Gnocchi "
            "and Tiramisu available today?"
        ),
        context=RESTAURANT_CONTEXT,
    ),

    BenchmarkCase(
        case_id="restaurant_03",
        domain="restaurant",
        reference=(
            "Could you tell me how long "
            "the delivery will take?"
        ),
        context=RESTAURANT_CONTEXT,
    ),

    BenchmarkCase(
        case_id="healthcare_01",
        domain="healthcare",
        reference=(
            "I would like to book an appointment "
            "with Dr. Mehta in the Endocrinology department."
        ),
        context=HEALTHCARE_CONTEXT,
    ),

    BenchmarkCase(
        case_id="healthcare_02",
        domain="healthcare",
        reference=(
            "My doctor recommended an HbA1c test "
            "and prescribed Metformin."
        ),
        context=HEALTHCARE_CONTEXT,
    ),

    BenchmarkCase(
        case_id="healthcare_03",
        domain="healthcare",
        reference=(
            "Can I reschedule my appointment "
            "to next Monday morning?"
        ),
        context=HEALTHCARE_CONTEXT,
    ),

    BenchmarkCase(
        case_id="banking_01",
        domain="banking",
        reference=(
            "I want to add a Beneficiary "
            "and transfer money using NEFT."
        ),
        context=BANKING_CONTEXT,
    ),

    BenchmarkCase(
        case_id="banking_02",
        domain="banking",
        reference=(
            "Could you verify the IFSC code "
            "before initiating the RTGS transaction?"
        ),
        context=BANKING_CONTEXT,
    ),

    BenchmarkCase(
        case_id="banking_03",
        domain="banking",
        reference=(
            "I would like to speak "
            "with a customer support representative."
        ),
        context=BANKING_CONTEXT,
    ),

    BenchmarkCase(
        case_id="technology_01",
        domain="technology",
        reference=(
            "VoxFlow uses gRPC and WebSocket "
            "for real-time audio transport."
        ),
        context=TECHNOLOGY_CONTEXT,
    ),

    BenchmarkCase(
        case_id="technology_02",
        domain="technology",
        reference=(
            "We deploy PostgreSQL and Redis "
            "alongside Kubernetes services."
        ),
        context=TECHNOLOGY_CONTEXT,
    ),

    BenchmarkCase(
        case_id="technology_03",
        domain="technology",
        reference=(
            "The application is currently running "
            "on my local machine."
        ),
        context=TECHNOLOGY_CONTEXT,
    ),
)