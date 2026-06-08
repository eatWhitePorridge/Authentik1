plan = request.context.get("flow_plan")
prompt_data = {}
if plan:
    prompt_data = plan.context.get("prompt_data", {})
if not prompt_data:
    prompt_data = request.context.get("prompt_data", {})

username = prompt_data.get("username")
if username:
    existing = ak_user_by(username=username)
    if existing and plan:
        plan.context["pending_user"] = existing
        ak_logger.info("findorcreate: reusing existing user " + str(username))
    else:
        ak_logger.info("findorcreate: will create new user " + str(username))

return True
