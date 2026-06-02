EMAIL = "email"
PUSH = "push"
FEED = "feed"
WEBSOCKET = "websocket"

CHANNELS = [EMAIL, PUSH, FEED, WEBSOCKET]

CHANNEL_CHOICES = [(channel, channel) for channel in CHANNELS]

# Generics
WEEKLY_MAIL = "weekly_mail"

# Event
EVENT_BUMP = "event_bump"
EVENT_ADMIN_REGISTRATION = "event_admin_registration"
EVENT_ADMIN_UNREGISTRATION = "event_admin_unregistration"
EVENT_PAYMENT_OVERDUE = "event_payment_overdue"
EVENT_PAYMENT_OVERDUE_CREATOR = "event_payment_overdue_creator"

# Meeting
MEETING_INVITE = "meeting_invite"
MEETING_INVITATION_REMINDER = "meeting_invitation_reminder"

# Lending
LENDING_REQUEST = "lending_request"
LENDING_REQUEST_STATUS_UPDATE = "lending_request_status_update"

# Penalty
PENALTY_CREATION = "penalty_creation"

# Inactive user
INACTIVE_WARNING = "inactive_warning"

# Delete user
DELETED_WARNING = "deleted_warning"

# Restricted Mail
RESTRICTED_MAIL_SENT = "restricted_mail_sent"

# Company
COMPANY_INTEREST_CREATED = "company_interest_created"

# Survey
SURVEY_CREATED = "survey_created"

# Comment
COMMENT_REPLY = "comment_reply"

# Notifications
ANNOUNCEMENT = "announcement"

# Followers
REGISTRATION_REMINDER = "registration_reminder"

# User-facing notification categories
ACTIVITY = "activity"
ARTICLE_COMMENT = "article_comment"
FOLLOW_REMINDER = "follow_reminder"
SYSTEM_ANNOUNCEMENT = "system_announcement"

NOTIFICATION_TYPES = [
    LENDING_REQUEST,
    LENDING_REQUEST_STATUS_UPDATE,
    ANNOUNCEMENT,
    RESTRICTED_MAIL_SENT,
    WEEKLY_MAIL,
    EVENT_BUMP,
    EVENT_ADMIN_REGISTRATION,
    EVENT_ADMIN_UNREGISTRATION,
    EVENT_PAYMENT_OVERDUE,
    MEETING_INVITE,
    MEETING_INVITATION_REMINDER,
    PENALTY_CREATION,
    COMMENT_REPLY,
    REGISTRATION_REMINDER,
    SURVEY_CREATED,
    EVENT_PAYMENT_OVERDUE_CREATOR,
    COMPANY_INTEREST_CREATED,
    INACTIVE_WARNING,
    DELETED_WARNING,
    ACTIVITY,
    ARTICLE_COMMENT,
    FOLLOW_REMINDER,
    SYSTEM_ANNOUNCEMENT,
]

NOTIFICATION_CHOICES = [
    (notification, notification) for notification in NOTIFICATION_TYPES
]

# Mapping from internal notification types to user-facing categories
NOTIFICATION_TYPE_TO_CATEGORY = {
    EVENT_BUMP: ACTIVITY,
    EVENT_ADMIN_REGISTRATION: ACTIVITY,
    EVENT_ADMIN_UNREGISTRATION: ACTIVITY,
    EVENT_PAYMENT_OVERDUE: ACTIVITY,
    EVENT_PAYMENT_OVERDUE_CREATOR: ACTIVITY,
    MEETING_INVITE: ACTIVITY,
    MEETING_INVITATION_REMINDER: ACTIVITY,
    COMMENT_REPLY: ARTICLE_COMMENT,
    REGISTRATION_REMINDER: FOLLOW_REMINDER,
    ANNOUNCEMENT: SYSTEM_ANNOUNCEMENT,
}

# Mapping from feed verb IDs to notification categories
VERB_TO_NOTIFICATION_CATEGORY = {
    1: ACTIVITY,
    2: ACTIVITY,
    3: ACTIVITY,
    4: ACTIVITY,
    5: ACTIVITY,
    6: ACTIVITY,
    7: ACTIVITY,
    8: SYSTEM_ANNOUNCEMENT,
    9: SYSTEM_ANNOUNCEMENT,
    10: ACTIVITY,
    11: ARTICLE_COMMENT,
    12: ARTICLE_COMMENT,
    13: ACTIVITY,
    14: ACTIVITY,
}
