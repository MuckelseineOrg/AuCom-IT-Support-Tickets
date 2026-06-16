"""Single source of truth for the application version (Semantic Versioning).

This value is read at runtime (admin console `status`, web footer) and by the
installer build: installer/Build-Setup.ps1 reads and bumps __version__ here,
then syncs the same value into installer/SupportTickets.iss before compiling.
App and installer therefore always carry the same version.

Do not edit by hand for a release — let Build-Setup.ps1 increment it.
"""
__version__ = "0.2.0"
