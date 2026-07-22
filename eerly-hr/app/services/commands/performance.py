from uuid import UUID
from decimal import Decimal
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.talent import Performance
from app.database.repositories import performance_repo
from app.services.pipeline import execute_write_pipeline
from app.domain.entities.exceptions import BusinessRuleValidationException, EntityNotFoundException

class PerformanceCommandService:
    """Orchestrates Performance write operations and state transitions."""
    
    def submit_review(
        self,
        db: Session,
        actor: Employee,
        performance_id: UUID,
        score: Decimal,
        comments: str
    ) -> Performance:
        
        # 1. Input Validation
        def input_val():
            if not performance_id:
                raise BusinessRuleValidationException("Performance ID is required.")
            if score is None:
                raise BusinessRuleValidationException("Score is required.")
            if not comments.strip():
                raise BusinessRuleValidationException("Comments are required.")

        # 2. Business Validation (Score boundary & state transition check)
        def business_val():
            if score < Decimal("1.00") or score > Decimal("5.00"):
                raise BusinessRuleValidationException("Performance score must be between 1.00 and 5.00.")
            
            review = performance_repo.get_by_id(db, performance_id, actor.organization_id)
            if not review:
                raise EntityNotFoundException("PerformanceReview", str(performance_id))
                
            if review.status != "Draft":
                raise BusinessRuleValidationException(
                    f"Cannot submit review in status '{review.status}'. Must be in 'Draft'."
                )

        # 8. Repository Transaction
        def repo_tx():
            review = performance_repo.get_by_id(db, performance_id, actor.organization_id)
            review.score = score
            review.comments = comments
            review.status = "Completed"
            review.touch(updated_by=actor.id)
            performance_repo.save(db, review)
            return review

        # 10. Domain Event
        def domain_event(result):
            # Returns None here or we can define a performance completed event if needed
            return None

        # 11. Notification
        def notif_msg(result):
            return f"Your performance review for {result.review_date} has been completed with a score of {result.score}."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="performance:submit",
            entitlement_name="performance",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="SUBMIT_PERFORMANCE_REVIEW",
            audit_entity_name="Performance",
            domain_event_fn=domain_event,
            notification_title="Performance Review Completed",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result.employee_id
        )

performance_command_service = PerformanceCommandService()
