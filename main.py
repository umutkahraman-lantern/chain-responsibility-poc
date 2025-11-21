from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum


class ValidationResult:
    """Result of a validation step"""
    def __init__(self, success: bool, message: str, data: Optional[Dict[str, Any]] = None):
        self.success = success
        self.message = message
        self.data = data or {}


class CoverageStatus(Enum):
    COVERED = "covered"
    NOT_COVERED = "not_covered"


@dataclass
class PlanDetails:
    plan_id: str
    start_date: datetime
    end_date: datetime
    covered_categories: list[str]


@dataclass
class Coverage:
    coverage_id: str
    member_id: str
    start_date: datetime
    end_date: datetime
    plan_details: Optional[PlanDetails] = None


@dataclass
class ServiceRequest:
    service_id: str
    member_id: str
    service_date: datetime
    procedure_code: str
    procedure_category: str
    coverage: Optional[Coverage] = None


class ValidationHandler(ABC):
    """Abstract base handler for validation chain"""
    
    def __init__(self):
        self._next_handler: Optional[ValidationHandler] = None
    
    def set_next(self, handler: 'ValidationHandler') -> 'ValidationHandler':
        """Set the next handler in the chain"""
        self._next_handler = handler
        return handler
    
    @abstractmethod
    def handle(self, request: ServiceRequest) -> ValidationResult:
        """Handle the validation step"""
        pass
    
    def _pass_to_next(self, request: ServiceRequest) -> ValidationResult:
        """Pass request to next handler if exists"""
        if self._next_handler:
            return self._next_handler.handle(request)
        return ValidationResult(True, "All validations passed")


class CoverageObjectValidator(ValidationHandler):
    """1.1 Is there a coverage object for this service?"""
    
    def handle(self, request: ServiceRequest) -> ValidationResult:
        if request.coverage is None:
            return ValidationResult(False, "Fail: No coverage object")
        
        print("✓ Step 1.1: Coverage object exists")
        return self._pass_to_next(request)


class PlanDetailsValidator(ValidationHandler):
    """1.2 Are plan details attached to coverage?"""
    
    def handle(self, request: ServiceRequest) -> ValidationResult:
        if request.coverage.plan_details is None:
            return ValidationResult(False, "Fail: No plan details")
        
        print("✓ Step 1.2: Plan details attached")
        return self._pass_to_next(request)


class ServiceDateInPlanValidator(ValidationHandler):
    """1.3 Service date within plan start/end?"""
    
    def handle(self, request: ServiceRequest) -> ValidationResult:
        plan = request.coverage.plan_details
        
        if not (plan.start_date <= request.service_date <= plan.end_date):
            return ValidationResult(False, "Fail: No active coverage during service")
        
        print("✓ Step 1.3: Service date within plan period")
        return self._pass_to_next(request)


class ServiceDateInCoverageValidator(ValidationHandler):
    """1.4 Service date within member coverage?"""
    
    def handle(self, request: ServiceRequest) -> ValidationResult:
        coverage = request.coverage
        
        if not (coverage.start_date <= request.service_date <= coverage.end_date):
            return ValidationResult(False, "Fail: No active coverage during service")
        
        print("✓ Step 1.4: Service date within member coverage")
        return self._pass_to_next(request)


class ProcedureCategoryValidator(ValidationHandler):
    """1.5 & 1.6 Get procedure category & compare to plan"""
    
    def handle(self, request: ServiceRequest) -> ValidationResult:
        plan = request.coverage.plan_details
        
        print(f"✓ Step 1.5: Procedure category identified: {request.procedure_category}")
        
        # Check if category is covered
        if request.procedure_category not in plan.covered_categories:
            return ValidationResult(False, "Fail: Procedure not covered by plan")
        
        print("✓ Step 1.6: Procedure category is covered by plan")
        return self._pass_to_next(request)


class MemberCoverageValidator:
    """Main validator that orchestrates the chain"""
    
    def __init__(self):
        # Build the chain
        self.chain = CoverageObjectValidator()
        self.chain.set_next(PlanDetailsValidator()) \
                  .set_next(ServiceDateInPlanValidator()) \
                  .set_next(ServiceDateInCoverageValidator()) \
                  .set_next(ProcedureCategoryValidator())
    
    def validate(self, request: ServiceRequest) -> ValidationResult:
        """Run the validation chain"""
        print(f"\n{'='*60}")
        print(f"Validating service request: {request.service_id}")
        print(f"{'='*60}")
        
        result = self.chain.handle(request)
        
        print(f"\n{'='*60}")
        if result.success:
            print(f"✅ VALIDATION PASSED: {result.message}")
        else:
            print(f"❌ VALIDATION FAILED: {result.message}")
        print(f"{'='*60}\n")
        
        return result


# Example usage
def main():
    # Create a valid service request
    valid_plan = PlanDetails(
        plan_id="PLAN-001",
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 12, 31),
        covered_categories=["preventive", "diagnostic", "surgery"]
    )
    
    valid_coverage = Coverage(
        coverage_id="COV-001",
        member_id="M-12345",
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 12, 31),
        plan_details=valid_plan
    )
    
    valid_request = ServiceRequest(
        service_id="SRV-001",
        member_id="M-12345",
        service_date=datetime(2025, 6, 15),
        procedure_code="P-123",
        procedure_category="preventive",
        coverage=valid_coverage
    )
    
    # Create validator and test valid request
    validator = MemberCoverageValidator()
    validator.validate(valid_request)
    
    # Test Case 2: No coverage object
    invalid_request_1 = ServiceRequest(
        service_id="SRV-002",
        member_id="M-12346",
        service_date=datetime(2025, 6, 15),
        procedure_code="P-124",
        procedure_category="preventive",
        coverage=None
    )
    validator.validate(invalid_request_1)
    
    # Test Case 3: No plan details
    coverage_no_plan = Coverage(
        coverage_id="COV-002",
        member_id="M-12347",
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 12, 31),
        plan_details=None
    )
    
    invalid_request_2 = ServiceRequest(
        service_id="SRV-003",
        member_id="M-12347",
        service_date=datetime(2025, 6, 15),
        procedure_code="P-125",
        procedure_category="preventive",
        coverage=coverage_no_plan
    )
    validator.validate(invalid_request_2)
    
    # Test Case 4: Service date outside plan period
    invalid_request_3 = ServiceRequest(
        service_id="SRV-004",
        member_id="M-12345",
        service_date=datetime(2024, 6, 15),  # Before plan start
        procedure_code="P-126",
        procedure_category="preventive",
        coverage=valid_coverage
    )
    validator.validate(invalid_request_3)
    
    # Test Case 5: Procedure not covered
    invalid_request_4 = ServiceRequest(
        service_id="SRV-005",
        member_id="M-12345",
        service_date=datetime(2025, 6, 15),
        procedure_code="P-127",
        procedure_category="cosmetic",  # Not in covered categories
        coverage=valid_coverage
    )
    validator.validate(invalid_request_4)


if __name__ == "__main__":
    main()
