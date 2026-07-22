from uuid import UUID
from datetime import date
from sqlalchemy.orm import Session
from app.database.models.auth import Employee
from app.database.models.operation import Asset
from app.database.repositories import asset_repo, employee_repo
from app.services.pipeline import execute_write_pipeline
from app.services.events.events import AssetAssigned, AssetReturned
from app.domain.entities.exceptions import BusinessRuleValidationException, EntityNotFoundException

class AssetCommandService:
    """Orchestrates Asset workflows (Assign, Return) adhering to business validations."""
    
    def assign_asset(
        self,
        db: Session,
        actor: Employee,
        asset_id: UUID,
        employee_id: UUID
    ) -> Asset:
        
        # 1. Input Validation
        def input_val():
            if not asset_id:
                raise BusinessRuleValidationException("Asset ID is required.")
            if not employee_id:
                raise BusinessRuleValidationException("Employee ID is required.")

        # 2. Business Validation (Verify asset and employee exists, and verify asset is free)
        def business_val():
            asset = asset_repo.get_by_id(db, asset_id, actor.organization_id)
            if not asset:
                raise EntityNotFoundException("Asset", str(asset_id))
            if asset.assigned_to is not None:
                raise BusinessRuleValidationException(
                    f"Asset is already assigned to employee ID {asset.assigned_to}."
                )
            
            emp = employee_repo.get_by_id(db, employee_id, actor.organization_id)
            if not emp:
                raise EntityNotFoundException("Employee", str(employee_id))

        # 8. Repository Transaction
        def repo_tx():
            asset = asset_repo.get_by_id(db, asset_id, actor.organization_id)
            asset.assigned_to = employee_id
            asset.assigned_date = date.today()
            asset.touch(updated_by=actor.id)
            asset_repo.save(db, asset)
            return asset

        # 10. Domain Event
        def domain_event(result):
            return AssetAssigned(asset_id=result.id, employee_id=employee_id)

        # 11. Notification
        def notif_msg(result):
            return f"Asset '{result.name}' (S/N: {result.serial_number}) has been assigned to you."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="asset:update",
            entitlement_name="assets",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="ASSIGN_ASSET",
            audit_entity_name="Asset",
            domain_event_fn=domain_event,
            notification_title="Asset Assigned",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: employee_id
        )

    def return_asset(
        self,
        db: Session,
        actor: Employee,
        asset_id: UUID
    ) -> Asset:
        
        # 1. Input Validation
        def input_val():
            if not asset_id:
                raise BusinessRuleValidationException("Asset ID is required.")

        # 2. Business Validation (Verify exists and is assigned)
        def business_val():
            asset = asset_repo.get_by_id(db, asset_id, actor.organization_id)
            if not asset:
                raise EntityNotFoundException("Asset", str(asset_id))
            if asset.assigned_to is None:
                raise BusinessRuleValidationException("Asset is not currently assigned to any employee.")

        # 8. Repository Transaction
        def repo_tx():
            asset = asset_repo.get_by_id(db, asset_id, actor.organization_id)
            previous_owner = asset.assigned_to
            asset.assigned_to = None
            asset.assigned_date = None
            asset.touch(updated_by=actor.id)
            asset_repo.save(db, asset)
            # Store previous owner inside the return result object for event/notification
            asset._prev_owner = previous_owner
            return asset

        # 10. Domain Event
        def domain_event(result):
            return AssetReturned(asset_id=result.id, employee_id=result._prev_owner)

        # 11. Notification
        def notif_msg(result):
            return f"Asset '{result.name}' (S/N: {result.serial_number}) has been registered as returned."

        return execute_write_pipeline(
            db=db,
            actor=actor,
            input_validation_fn=input_val,
            business_validation_fn=business_val,
            duplicate_detection_fn=lambda: None,
            permission_name="asset:update",
            entitlement_name="assets",
            approval_validation_fn=None,
            repository_transaction_fn=repo_tx,
            audit_action="RETURN_ASSET",
            audit_entity_name="Asset",
            domain_event_fn=domain_event,
            notification_title="Asset Returned",
            notification_message_fn=notif_msg,
            notification_employee_id_fn=lambda result: result._prev_owner
        )

asset_command_service = AssetCommandService()
