class DomainException(Exception):
    """Base class for all domain-related exceptions."""
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class BusinessRuleValidationException(DomainException):
    """Exception thrown when a business rule validation fails."""
    pass


class EntityNotFoundException(DomainException):
    """Exception thrown when a requested entity cannot be found."""
    def __init__(self, entity_name: str, entity_id: str) -> None:
        self.entity_name = entity_name
        self.entity_id = entity_id
        super().__init__(f"Entity '{entity_name}' with ID '{entity_id}' was not found.")


class DuplicateEntityException(DomainException):
    """Exception thrown when a duplicate entity is detected."""
    pass


class PermissionDeniedException(DomainException):
    """Exception thrown when an operation violates permission rules."""
    pass


class EntitlementException(DomainException):
    """Exception thrown when an operation exceeds subscription/plan limits."""
    pass


class ConcurrencyException(DomainException):
    """Exception thrown during optimistic lock failure (version conflicts)."""
    pass
