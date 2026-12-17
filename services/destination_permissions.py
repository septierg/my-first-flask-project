
from models.user_trip import UserTrip


def can_edit_destination(destination, user):
    """
    Determine whether a user can edit a destination.

    Rules:
    1. Administrators can edit every destination.
    2. A creator can edit their own destination
       if no other user has used it in a trip.
    3. Anonymous users and other standard users
       cannot edit the destination.
    """

    # Anonymous users cannot edit destinations.
    if not user or not user.is_authenticated:
        return False

    # Administrators can edit every destination.
    if user.is_admin:
        return True

    # Only the original creator can edit
    # a community-created destination.
    if destination.created_by_id != user.id:
        return False

    # Check whether another user has used this destination.
    other_user_trip = UserTrip.query.filter(
        UserTrip.destination_id == destination.id,
        UserTrip.user_id != user.id
    ).first()

    # The creator can edit only if no other user
    # has an associated trip.
    return other_user_trip is None
