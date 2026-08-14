"""CRM-142 — phân quyền xem lead theo nhóm (WIP, CI đang fail)."""


def visible_leads(user, all_leads):
    """Trả về các lead mà user được phép xem.

    BUG (đang sửa ở PR #87): chưa lọc đúng theo group của user, khiến test
    test_lead_scope_group_filter thất bại.
    """
    if user.is_admin:
        return all_leads
    return [lead for lead in all_leads if lead.group_id == user.group_id]
