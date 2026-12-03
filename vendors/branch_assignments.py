from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from users.models import User
from vendors.models import (
    BranchDispatcherAssignment,
    VendorBranch,
    VendorConfigurationAuditLog,
    record_vendor_configuration_audit,
)


def active_dispatcher_count(branch, *, excluding_dispatcher_id=None):
    assignments = BranchDispatcherAssignment.objects.filter(
        branch=branch,
        is_active=True,
        dispatcher__is_active=True,
        dispatcher__role=User.Role.DISPATCHER,
        dispatcher__vendor_id=branch.vendor_id,
    )
    if excluding_dispatcher_id:
        assignments = assignments.exclude(dispatcher_id=excluding_dispatcher_id)
    return assignments.count()


def ensure_branch_staffed(branch, *, excluding_dispatcher_id=None):
    if branch.status == VendorBranch.Status.ACTIVE and not active_dispatcher_count(
        branch, excluding_dispatcher_id=excluding_dispatcher_id
    ):
        raise ValidationError(
            "An active branch must have at least one active assigned Dispatcher."
        )


@transaction.atomic
def lock_and_validate_order_branch(*, user_id, branch_id, vendor_id):
    """Recheck order branch access under locks immediately before order creation.

    Dispatcher writes follow the same user -> branch -> assignment lock order as
    assignment and revocation operations, so a revocation or suspension either
    completes first and is observed here, or waits until the order transaction
    commits.
    """
    from django.core.exceptions import ValidationError

    from vendors.models import Vendor

    user = User.objects.select_for_update().get(pk=user_id)
    if not user.is_active:
        raise ValidationError("Your account is inactive.")

    branch = VendorBranch.objects.select_for_update().select_related("vendor").filter(
        pk=branch_id,
    ).first()
    if branch is None:
        raise ValidationError("The selected branch is unavailable.")
    if branch.status != VendorBranch.Status.ACTIVE:
        raise ValidationError("Orders can only be created for active branches.")
    if branch.vendor_id != vendor_id or branch.vendor.status != Vendor.Status.ACTIVE:
        raise ValidationError("The selected branch must belong to an active order vendor.")

    if user.role == User.Role.SUPER_ADMIN:
        return branch

    from users.api.permissions import vendor_id_for_user

    current_vendor_id = vendor_id_for_user(user)
    if current_vendor_id is None or current_vendor_id != branch.vendor_id:
        raise ValidationError("You cannot create orders for this vendor.")
    if user.role == User.Role.VENDOR_ADMIN:
        return branch
    if user.role != User.Role.DISPATCHER:
        raise ValidationError("Your account cannot create orders.")

    assignment = BranchDispatcherAssignment.objects.select_for_update().filter(
        branch=branch,
        dispatcher=user,
        is_active=True,
    ).first()
    if assignment is None:
        raise ValidationError("You are not assigned to this active branch.")
    return branch


@transaction.atomic
def assign_dispatcher(*, branch_id, dispatcher_id, actor):
    # Lock the user first everywhere assignments can race with account deactivation.
    dispatcher = User.objects.select_for_update().get(pk=dispatcher_id)
    branch = VendorBranch.objects.select_for_update().select_related("vendor").get(pk=branch_id)
    if dispatcher.role != User.Role.DISPATCHER:
        raise ValidationError({"dispatcher": "Only Dispatcher accounts can be assigned."})
    if not dispatcher.is_active:
        raise ValidationError({"dispatcher": "The Dispatcher account must be active."})
    if dispatcher.vendor_id != branch.vendor_id:
        raise ValidationError({"dispatcher": "The Dispatcher must belong to this vendor."})
    if branch.status != VendorBranch.Status.ACTIVE:
        raise ValidationError({"branch": "Dispatchers can only be assigned to active branches."})

    assignment, created = BranchDispatcherAssignment.objects.get_or_create(
        branch=branch,
        dispatcher=dispatcher,
        defaults={"assigned_by": actor, "is_active": True},
    )
    if not created and not assignment.is_active:
        previous = {"is_active": False, "revoked_at": assignment.revoked_at.isoformat() if assignment.revoked_at else None}
        assignment.is_active = True
        assignment.assigned_by = actor
        assignment.assigned_at = timezone.now()
        assignment.revoked_by = None
        assignment.revoked_at = None
        assignment.save(update_fields=("is_active", "assigned_by", "assigned_at", "revoked_by", "revoked_at"))
    else:
        previous = {}
    if created or previous:
        record_vendor_configuration_audit(
            vendor=branch.vendor,
            actor=actor,
            category=VendorConfigurationAuditLog.Category.DISPATCHER_ASSIGNMENT,
            record_type="BranchDispatcherAssignment",
            record_id=assignment.pk,
            previous_values=previous,
            new_values={
                "branch_id": str(branch.pk),
                "dispatcher_id": str(dispatcher.pk),
                "action": "ASSIGNED",
                "is_active": True,
            },
        )
    return assignment


@transaction.atomic
def revoke_dispatcher_assignment(*, assignment_id, branch_id, actor):
    assignment_ref = BranchDispatcherAssignment.objects.only("dispatcher_id").get(
        pk=assignment_id, branch_id=branch_id
    )
    User.objects.select_for_update().get(pk=assignment_ref.dispatcher_id)
    branch = VendorBranch.objects.select_for_update().select_related("vendor").get(pk=branch_id)
    assignment = BranchDispatcherAssignment.objects.select_for_update().select_related("dispatcher").get(
        pk=assignment_id, branch=branch
    )
    if not assignment.is_active:
        return assignment
    ensure_branch_staffed(branch, excluding_dispatcher_id=assignment.dispatcher_id)
    previous = {"is_active": True}
    assignment.is_active = False
    assignment.revoked_by = actor
    assignment.revoked_at = timezone.now()
    assignment.save(update_fields=("is_active", "revoked_by", "revoked_at"))
    record_vendor_configuration_audit(
        vendor=branch.vendor,
        actor=actor,
        category=VendorConfigurationAuditLog.Category.DISPATCHER_ASSIGNMENT,
        record_type="BranchDispatcherAssignment",
        record_id=assignment.pk,
        previous_values=previous,
        new_values={
            "branch_id": str(branch.pk),
            "dispatcher_id": str(assignment.dispatcher_id),
            "action": "REVOKED",
            "is_active": False,
            "revoked_at": assignment.revoked_at.isoformat(),
        },
    )
    return assignment


@transaction.atomic
def revoke_all_dispatcher_assignments(*, dispatcher_id, actor):
    """Revoke a dispatcher's active branch grants before changing their role."""
    User.objects.select_for_update().get(pk=dispatcher_id)
    assignment_ids = list(
        BranchDispatcherAssignment.objects.filter(
            dispatcher_id=dispatcher_id,
            is_active=True,
        ).order_by("branch_id", "pk").values_list("pk", "branch_id")
    )
    for assignment_id, branch_id in assignment_ids:
        revoke_dispatcher_assignment(
            assignment_id=assignment_id,
            branch_id=branch_id,
            actor=actor,
        )


@transaction.atomic
def ensure_dispatcher_can_be_deactivated(dispatcher):
    locked_dispatcher = User.objects.select_for_update().get(pk=dispatcher.pk)
    branch_ids = list(
        # Include suspended branches too: activation and account deactivation must
        # serialize on the same branch row, then evaluate its current status.
        BranchDispatcherAssignment.objects.filter(
            dispatcher=locked_dispatcher,
            is_active=True,
        ).values_list("branch_id", flat=True)
    )
    branches = VendorBranch.objects.select_for_update().filter(pk__in=branch_ids).order_by("pk")
    for branch in branches:
        ensure_branch_staffed(branch, excluding_dispatcher_id=locked_dispatcher.pk)

