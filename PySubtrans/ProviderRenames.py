from PySubtrans.Helpers.Version import VersionNumberLessThan

# Providers that changed their name, keyed by the first version to use the new name, oldest first.
# The version must be later than the last release that used the old name, or its saved settings will not be updated.
PROVIDER_RENAMES : dict[str, dict[str, str]] = {
    'v1.8.1': {'UberLLM': 'MartLLM'},
}

def GetProviderRenames(since_version : str = '') -> dict[str, str]:
    """
    Map old provider names to their current names, for every rename later than the given version.

    Includes all renames if no version is given, for names that were not saved with a version.
    """
    renames : dict[str, str] = {}
    for version, version_renames in PROVIDER_RENAMES.items():
        if not VersionNumberLessThan(since_version, version):
            continue

        for old_name, new_name in version_renames.items():
            # A provider may have been renamed more than once since the given version
            for earlier_name, current_name in renames.items():
                if current_name == old_name:
                    renames[earlier_name] = new_name

            renames[old_name] = new_name

    return renames
