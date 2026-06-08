return request.user.name.split()[0] if request.user.name else request.user.username
