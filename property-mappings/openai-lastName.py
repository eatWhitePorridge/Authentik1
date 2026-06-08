return request.user.name.split()[-1] if request.user.name and len(request.user.name.split()) > 1 else ""
