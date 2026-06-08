# SAML NameID mapping. Replace example.com with the verified SSO email domain.
return request.user.username + chr(64) + "example.com"
