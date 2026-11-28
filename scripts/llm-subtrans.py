import logging

from check_imports import check_required_imports
check_required_imports(['PySubtrans'])

from PySubtrans.Helpers.Localization import _
from scripts.subtrans_common import (
    InitLogger,
    CreateArgParser,
    CreateOptions,
    CreateProject,
    GetGatewayNames,
    ResolveGatewayProvider,
    TranslateProject,
)



# Parse command line arguments
parser = CreateArgParser("Translates subtitles using OpenRouter, another gateway or a custom AI model server")
parser.add_argument('-s', '--server', type=str, default=None, help="Address of the server including port (e.g. http://localhost:1234). If neither --server nor --gateway is specified, uses OpenRouter")
parser.add_argument('-g', '--gateway', type=str, default=None, help="Name of a gateway provider to use instead of OpenRouter (e.g. \"Requesty\" or \"Atlas Cloud\"). Uses the gateway's own model and API key settings, including its <PREFIX>_API_KEY environment variable")
parser.add_argument('-e', '--endpoint', type=str, default=None, help="Endpoint to call on the server (e.g. /v1/completions)")
parser.add_argument('-k', '--apikey', type=str, default=None, help="API Key (if required)")
parser.add_argument('-m', '--model', type=str, default=None, help="Model to use if the server allows it to be specified")
parser.add_argument('--auto', action='store_true', help="(OpenRouter only) Use OpenRouter's automatic model selection")
parser.add_argument('--chat', action='store_true', help="Use chat format requests for the endpoint")
parser.add_argument('--systemmessages', action='store_true', help="Indicates that the endpoint supports system messages in chat requests")
args = parser.parse_args()

# Determine provider: a named gateway, a custom server, or OpenRouter by default
provider = "Custom Server" if args.server else "OpenRouter"

if args.gateway:
    if args.server:
        parser.error(_("--gateway cannot be combined with --server"))

    gateway = ResolveGatewayProvider(args.gateway)
    if not gateway:
        parser.error(_("Unknown gateway '{name}'. Available gateways: {gateways}").format(name=args.gateway, gateways=", ".join(GetGatewayNames())))

    provider = gateway

    custom_server_args = [name for name, used in (('--endpoint', args.endpoint), ('--chat', args.chat), ('--systemmessages', args.systemmessages)) if used]
    if custom_server_args:
        parser.error(_("Custom Server options cannot be combined with --gateway: {options}").format(options=", ".join(custom_server_args)))

    if args.auto and provider != "OpenRouter":
        parser.error(_("--auto is only supported by the OpenRouter gateway"))

logger_options = InitLogger("llm-subtrans", args.debug)

try:
    if provider != "Custom Server":
        options = CreateOptions(
            args,
            provider,
            api_key=args.apikey,
            model=args.model,
            use_default_model=args.auto,
        )
    else:
        options = CreateOptions(
            args,
            provider,
            api_key=args.apikey,
            endpoint=args.endpoint,
            model=args.model,
            server_address=args.server,
            supports_conversation=args.chat,
            supports_system_messages=args.systemmessages,
        )

    project = CreateProject(options, args)
    TranslateProject(project, options, verbose=args.verbose, preview=args.preview)

except Exception as e:
    logging.error(f"Error during subtitle translation: {e}")
    raise
