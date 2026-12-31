# users/views.py
# A view is a function that takes a request and returns a response.

# Django's built-in login tools.
from django.contrib.auth import authenticate, login, logout
# DRF decorators that turn plain functions into API views.
from rest_framework.decorators import api_view, permission_classes
# Rules for who may call a view.
from rest_framework.permissions import AllowAny, IsAuthenticated
# DRF's response class; it turns Python dicts into JSON.
from rest_framework.response import Response

# The two serializers from serializers.py.
from .serializers import RegisterSerializer, UserSerializer


# Only POST is allowed; other methods get a 405 error.
@api_view(["POST"])
# Anyone may call it, since they don't have an account yet.
@permission_classes([AllowAny])
# Django passes in the request object.
def register(request):
    # Hand the submitted data to the serializer.
    serializer = RegisterSerializer(data=request.data)
    # Check it; if invalid, stop here and return a 400 with the reasons.
    serializer.is_valid(raise_exception=True)
    # Calls RegisterSerializer.create().
    user = serializer.save()
    # Starts a session: the server remembers the user and the browser gets a cookie.
    login(request, user)  # log them in right away
    # Send back the new profile. 201 means "created".
    return Response(UserSerializer(user).data, status=201)


# POST only.
@api_view(["POST"])
# Open to logged-out visitors.
@permission_classes([AllowAny])
# Named login_view so it doesn't overwrite the imported login().
def login_view(request):
    # Checks the credentials. It does NOT log anyone in.
    user = authenticate(
        # Some login backends need the request.
        request,
        # .get returns None instead of crashing if the key is missing.
        username=request.data.get("username"),
        # The raw password; Django hashes it and compares.
        password=request.data.get("password"),
    )
    # None means the check failed.
    if user is None:
        # One vague message, so attackers can't learn which usernames exist.
        return Response({"detail": "Invalid username or password."}, status=400)
    # This is what actually logs them in.
    login(request, user)
    # Return their profile (status 200 by default).
    return Response(UserSerializer(user).data)


# POST only.
@api_view(["POST"])
# Must already be logged in.
@permission_classes([IsAuthenticated])
# Logout endpoint.
def logout_view(request):
    # Deletes the session.
    logout(request)
    # 204 means success with nothing to send back.
    return Response(status=204)


# GET reads the profile, PATCH changes part of it.
@api_view(["GET", "PATCH"])
# Logged-in users only.
@permission_classes([IsAuthenticated])
# "me" means whoever is making the request.
def me(request):
    # Is this an edit?
    if request.method == "PATCH":
        # Existing object + new data; partial=True means not every field is required.
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        # Validate, or return a 400.
        serializer.is_valid(raise_exception=True)
        # An existing object was given, so this calls update().
        serializer.save()
        # Return the updated profile.
        return Response(serializer.data)
    # Otherwise it's a GET: just return the profile.
    return Response(UserSerializer(request.user).data)