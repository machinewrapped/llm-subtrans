# Translation provider configuration

## Choose a provider

- **[Model Providers](#model-providers)** ([Anthropic](#anthropic), [DeepSeek](#deepseek), [Google Gemini](#google-gemini), [Mistral](#mistral), [OpenAI](#openai))
- **[Gateways](#gateways)** ([API Route](#api-route), [Atlara](#atlara), [Atlas Cloud](#atlas-cloud), [DemonRoute](#demonroute), [LiteLLM](#litellm), [MartLLM](#martllm), [OpenRouter](#openrouter), [Opper](#opper), [Requesty](#requesty), [Runcrate](#runcrate))
- **[Platforms](#platforms)** ([Amazon Bedrock](#amazon-bedrock), [OpenAI Azure](#openai-azure))
- **[Custom Server](#custom-server)** (a local model, or any server with an OpenAI-compatible API)

Then configure it in one of these ways:

- **GUI.** Choose your provider and model in **Provider Settings**.
- **Command line.** [Set up your terminal](#command-line-setup), then run the example for your provider.
- **Environment variables.** You can set environment variables for values that rarely change, such as provider API keys. In a source checkout, you can put them in a `.env` file in the project root.
- **Batch CLI.** Use [Batch translate a folder](#batch-translate-a-folder) to translate a directory of subtitles with the same settings.

## Command-line setup

Run the installer for your platform from the project folder. It creates or reuses `envsubtrans`, installs the required dependencies, and creates commands that run LLM-Subtrans from this checkout.

- **Windows.** Run `.\install.bat` in PowerShell.
- **macOS or Linux.** Run `./install.sh` in your terminal.

The generated commands use `envsubtrans` automatically. The examples below give the bare command name: run `gpt-subtrans` as `.\gpt-subtrans.cmd` on Windows or `./gpt-subtrans.sh` on macOS and Linux.

Replace `input.srt` with the path to your subtitles and `Spanish` with your target language. To choose a different model, copy its exact ID from the provider’s catalogue.

## Model Providers

### Anthropic

**Provider name** `Claude`

[Terms](https://www.anthropic.com/legal/commercial-terms) · [Privacy and legal resources](https://support.anthropic.com/en/collections/4078534-privacy-legal)

Anthropic’s [API rate limits](https://platform.claude.com/docs/en/api/rate-limits) depend on your usage tier.

```sh
claude-subtrans --model "claude-haiku-5-5" -l Spanish input.srt
```

| Setting                                                         | Environment variable | CLI flag          |
| --------------------------------------------------------------- | -------------------- | ----------------- |
| [API key](https://console.anthropic.com/settings/keys)          | `CLAUDE_API_KEY`     | `-k` / `--apikey` |
| [Model ID](https://platform.claude.com/docs/en/models/overview) | `CLAUDE_MODEL`       | `-m` / `--model`  |

### DeepSeek

**Provider name** `DeepSeek`

[Terms](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)

```sh
deepseek-subtrans --model "deepseek-flash" -l Spanish input.srt
```

| Setting | Environment variable | CLI flag |
| --- | --- | --- |
| [API key](https://platform.deepseek.com/api_keys) | `DEEPSEEK_API_KEY` | `-k` / `--apikey` |
| [Model ID](https://api-docs.deepseek.com/quick_start/pricing/) | `DEEPSEEK_MODEL` | `-m` / `--model` |
| Custom API base | `DEEPSEEK_API_BASE` | `-b` / `--apibase` |

For a custom deployment, set its API base in Provider Settings or the environment. Pass `--apibase` explicitly when using `deepseek-subtrans` with that deployment.

### Google Gemini

**Provider name** `Gemini`

[Terms](https://aistudio.google.com/docs/terms)

Gemini’s safety filters can block individual subtitle batches. See the [safety settings documentation](https://aistudio.google.com/docs/safety-settings).

Google's new naming scheme is built to age poorly, but [Gemini 4 Hydrogen](https://aistudio.google.com/docs/whats-new-gemini-4-hydrogen#migrate-from-gemini-3-8-flash) is the current small model equivalent to `gemini-flash-latest`.

```sh
gemini-subtrans --model "gemini-4-hydrogen" -l Spanish input.srt
```

| Setting                                             | Environment variable | CLI flag          |
| --------------------------------------------------- | -------------------- | ----------------- |
| [API key](https://aistudio.google.com/app/apikey)   | `GEMINI_API_KEY`     | `-k` / `--apikey` |
| [Model ID](https://aistudio.google.com/docs/models) | `GEMINI_MODEL`       | `-m` / `--model`  |

### Mistral

**Provider name** `Mistral`

[Terms](https://legal.mistral.ai/terms/commercial-terms-of-service/)

```sh
mistral-subtrans --model "mistral-large-4-0" -l Spanish input.srt
```

| Setting                                         | Environment variable | CLI flag          |
| ----------------------------------------------- | -------------------- | ----------------- |
| [API key](https://console.mistral.ai/api-keys/) | `MISTRAL_API_KEY`    | `-k` / `--apikey` |
| [Model ID](https://docs.mistral.ai/models)      | `MISTRAL_MODEL`      | `-m` / `--model`  |
| Custom server URL                               | `MISTRAL_SERVER_URL` | `--server_url`    |

### OpenAI

**Provider name** `OpenAI`

[Terms](https://openai.com/policies/services-agreement/) · [Privacy policy](https://openai.com/policies/privacy-policy/)

#### Use an API key

```sh
gpt-subtrans -k "YOUR_OPENAI_API_KEY" --model "gpt-6-luna" -l Spanish input.srt
```

If `OPENAI_API_KEY` is set in your environment or `.env` file, leave out `-k`.

#### Sign in with ChatGPT

Enable **Use ChatGPT plan** in the GUI, or run the command below. Sign in through your browser when prompted and use a model available to your plan.

```sh
gpt-subtrans --chatgpt --model "gpt-6-luna" -l Spanish input.srt
```

Translation draws from your plan’s usage allowance. OpenAI transcription still requires an API key. See [ChatGPT usage settings](https://chatgpt.com/settings/usage) and the [Sign in with ChatGPT](https://developers.openai.com/siwc/token-sharing-open-source) documentation.

#### Settings

| Setting | Environment variable | CLI flag |
| --- | --- | --- |
| [API key](https://platform.openai.com/account/api-keys) | `OPENAI_API_KEY` | `-k` / `--apikey` |
| [Model ID](https://developers.openai.com/api/docs/models) | `OPENAI_MODEL` | `-m` / `--model` |
| Use ChatGPT plan | `OPENAI_USE_CHATGPT_PLAN=true` | `--chatgpt` |
| Reasoning effort (defaults to `low`) | `OPENAI_REASONING_EFFORT` | N/A |
| Custom API base URL | `OPENAI_API_BASE` | `-b` / `--apibase` |
| Use HTTPX with a custom API base | N/A | `--httpx` |

Set reasoning effort on models that support it (the API is inconsistent about what it will accept for each model).

When using an API key, select **OpenAI** in **Provider Settings** and enter the custom URL in **API Base**. Custom URLs cannot be used with ChatGPT sign-in.

## Gateways

The GUI offers OpenRouter by default. To use another gateway, enable it on the **Gateways** tab of **Settings**. Then choose it in **Provider Settings** to translate a subtitle file, just as you would with a direct model provider.

On the command line, `llm-subtrans` uses OpenRouter by default. To use another gateway, pass its **Provider name** to `--gateway`, as shown below. Quote names containing spaces.

### API Route

**Provider name** `API Route`

[Terms](https://www.api-route.com/terms-of-service) · [Privacy policy](https://www.api-route.com/privacy-policy)

Enter your API key in **Provider Settings**. With **Use Default Model** off, the **Model** list shows the chat models available to your account. To change the model in the command below, copy an ID from the linked model catalogue.

```sh
llm-subtrans --gateway "API Route" --model "gpt-6.1-sol" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://www.api-route.com/api-keys) | `API_ROUTE_API_KEY` |
| [Model ID](https://www.api-route.com/pricing) | `API_ROUTE_MODEL` |
| Streaming (`True` or `False`) | `API_ROUTE_STREAM_RESPONSES` |
| Server override | `API_ROUTE_SERVER_ADDRESS` |

The default server is `https://global.api-route.com/`. If you set `API_ROUTE_SERVER_ADDRESS` to a different server, use its URL without the trailing `/v1`. LLM-Subtrans adds `/v1/chat/completions` to the address.

### Atlara

**Provider name** `Atlara`

[Terms](https://atlara.ai/terms) · [Privacy policy](https://atlara.ai/privacy)

Atlara is a local-first, OpenAI-compatible API: one key serves open models (DeepSeek, GLM, Qwen) and Claude, GPT and Gemini. Enter your API key in **Provider Settings**; the **Model** list shows its chat models. Model IDs are case-sensitive and used as listed, with or without a vendor prefix.

By default, Atlara may serve a request with its cloud model providers or with another Atlara user's computer, and you are not told whose computer it was. To keep your subtitles off other users' computers, turn off **Shared agent network** for your API key on the **API Keys** page at [cloud.atlara.ai](https://cloud.atlara.ai/), or turn off **Other people's machines** for the whole workspace under **Inference > Routing > Advanced settings**.

```sh
llm-subtrans --gateway "Atlara" --model "DeepSeek-V4.1-Flash" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://cloud.atlara.ai/) | `ATLARA_API_KEY` |
| [Model ID](https://cloud.atlara.ai/docs) | `ATLARA_MODEL` |
| Streaming (`True` or `False`) | `ATLARA_STREAM_RESPONSES` |
| Server override | `ATLARA_SERVER_ADDRESS` |

### Atlas Cloud

**Provider name** `Atlas Cloud`

[Terms](https://www.atlascloud.ai/model-api-service-agreement) · [Privacy policy](https://www.atlascloud.ai/docs/privacy)

Choose a chat model and keep its vendor prefix. The catalogue also lists models for other tasks.

```sh
llm-subtrans --gateway "Atlas Cloud" --model "openai/gpt-6-luna" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://www.atlascloud.ai/console/api-keys) | `ATLASCLOUD_API_KEY` |
| [Model ID](https://www.atlascloud.ai/models) | `ATLASCLOUD_MODEL` |
| Streaming (`True` or `False`) | `ATLASCLOUD_STREAM_RESPONSES` |
| Server override | `ATLASCLOUD_SERVER_ADDRESS` |

### DemonRoute

**Provider name** `DemonRoute`

[Terms](https://demonroute.com/terms) · [Privacy policy](https://demonroute.com/privacy)

The catalogue includes community fine-tunes of open-weight models. Use the full ID, such as `openai/gpt-oss-120b`.

```sh
llm-subtrans --gateway "DemonRoute" --model "openai/gpt-oss-120b" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://demonroute.com/login) | `DEMONROUTE_API_KEY` |
| [Model ID](https://demonroute.com/models) | `DEMONROUTE_MODEL` |
| Streaming (`True` or `False`) | `DEMONROUTE_STREAM_RESPONSES` |
| Server override | `DEMONROUTE_SERVER_ADDRESS` |

### Hopscotch

**Provider name** `Hopscotch`

[Terms](https://hopscotchlabs.ai/terms) · [Privacy policy](https://hopscotchlabs.ai/privacy)

Model IDs are `provider/model`, as listed by the catalogue (e.g. `z-ai/glm-5.3`). Only chat models are offered. Some models only accept a request with a maximum output length, so set `HOPSCOTCH_MAX_TOKENS` if a model asks for `max_tokens`. See the [Hopscotch documentation](https://docs.hopscotchlabs.ai/integrations/overview).

```sh
llm-subtrans --gateway "Hopscotch" --model "z-ai/glm-5.3" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://platform.hopscotchlabs.ai/keys) | `HOPSCOTCH_API_KEY` |
| [Model ID](https://hopscotchlabs.ai/models) | `HOPSCOTCH_MODEL` |
| Streaming (`True` or `False`) | `HOPSCOTCH_STREAM_RESPONSES` |
| Maximum output tokens | `HOPSCOTCH_MAX_TOKENS` |
| Server override | `HOPSCOTCH_SERVER_ADDRESS` |

### Impact Relay

**Provider name** `Impact Relay`

[Terms](https://impact-relay.com/terms) · [Privacy policy](https://impact-relay.com/privacy)

Use the ID as listed, without a vendor prefix. IDs ending in `-free` cost nothing; other models are paid from a prepaid balance.

```sh
llm-subtrans --gateway "Impact Relay" --model "qwen3.8-27b-free" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://impact-relay.com/api-keys) | `IMPACT_RELAY_API_KEY` |
| [Model ID](https://impact-relay.com/models) | `IMPACT_RELAY_MODEL` |
| Streaming (`True` or `False`) | `IMPACT_RELAY_STREAM_RESPONSES` |
| Server override | `IMPACT_RELAY_SERVER_ADDRESS` |

### LiteLLM

**Provider name** `LiteLLM`

[Terms](https://github.com/BerriAI/litellm/blob/main/LICENSE) (LiteLLM software license)

In a source install, add the optional dependency with `pip install -e ".[litellm]"`.

```sh
llm-subtrans --gateway "LiteLLM" --model "openai/gpt-6-luna" -l Spanish input.srt
```

| Setting | Environment variable | Notes |
| --- | --- | --- |
| API key | `LITELLM_API_KEY` | Supply a key or set the upstream provider’s credential variable, such as `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`. |
| Model ID | `LITELLM_MODEL` | Use the full ID in `provider/model` form, as in the example above. |
| Proxy API base | `LITELLM_API_BASE` | Set this URL if you use a self-hosted LiteLLM proxy. |

### MartLLM

**Provider name** `MartLLM` (formerly UberLLM)

[Terms](https://martllm.com/terms) · [Privacy policy](https://martllm.com/privacy)

Use the full vendor-prefixed ID. The catalogue lists prepaid pricing.

```sh
llm-subtrans --gateway "MartLLM" --model "deepseek/deepseek-v4.1-flash" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://martllm.com/signup) | `MARTLLM_API_KEY` |
| [Model ID](https://martllm.com/models) | `MARTLLM_MODEL` |
| Streaming (`True` or `False`) | `MARTLLM_STREAM_RESPONSES` |
| Server override | `MARTLLM_SERVER_ADDRESS` |

### OpenRouter

**Provider name** `OpenRouter`

[Terms](https://openrouter.ai/terms) · [Privacy policy](https://openrouter.ai/privacy)

#### Let OpenRouter choose the model

Enable **Use Default Model** in the GUI or run the command below. Set routing preferences in the [OpenRouter dashboard](https://openrouter.ai/settings/preferences).

```sh
llm-subtrans --auto -l Spanish input.srt
```

#### Choose a specific model

The catalogue lists free models and shows prices for paid models.

```sh
llm-subtrans --model "google/gemini-4-hydrogen" -l Spanish input.srt
```

#### Settings

| Setting | Environment variable | CLI flag |
| --- | --- | --- |
| [API key](https://openrouter.ai/settings/keys) | `OPENROUTER_API_KEY` | `-k` / `--apikey` |
| [Full model ID](https://openrouter.ai/models) | `OPENROUTER_MODEL` | `-m` / `--model` |
| Automatic model selection | N/A | `--auto` |

### Opper

**Provider name** `Opper`

[Terms](https://opper.ai/terms-of-service) · [Privacy policy](https://opper.ai/privacy-policy)

Use the pool name as listed, without adding a vendor prefix.

```sh
llm-subtrans --gateway "Opper" --model "gemini-4-hydrogen" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://platform.opper.ai) | `OPPER_API_KEY` |
| [Model pool name](https://opper.ai/models) | `OPPER_MODEL` |
| Streaming (`True` or `False`) | `OPPER_STREAM_RESPONSES` |
| Server override | `OPPER_SERVER_ADDRESS` |

### Requesty

**Provider name** `Requesty`

[Terms](https://www.requesty.ai/terms) · [Privacy policy](https://www.requesty.ai/privacy)

Copy the full ID, including the vendor prefix (`vendor/model`).

```sh
llm-subtrans --gateway "Requesty" --model "openai/gpt-6-luna" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://app.requesty.ai/api-keys) | `REQUESTY_API_KEY` |
| [Model ID](https://app.requesty.ai/models) | `REQUESTY_MODEL` |
| Streaming (`True` or `False`) | `REQUESTY_STREAM_RESPONSES` |
| Server override | `REQUESTY_SERVER_ADDRESS` |

### Runcrate

**Provider name** `Runcrate`

[Terms](https://www.runcrate.ai/terms) · [Privacy policy](https://runcrate.ai/privacy)

Copy the full ID, including the maker prefix and capitalization.

```sh
llm-subtrans --gateway "Runcrate" --model "deepseek-ai/DeepSeek-V4.1-Flash" -l Spanish input.srt
```

| Setting | Environment variable |
| --- | --- |
| [API key](https://runcrate.ai/dashboard/api-keys) | `RUNCRATE_API_KEY` |
| [Model ID](https://runcrate.ai/inference) | `RUNCRATE_MODEL` |
| Streaming (`True` or `False`) | `RUNCRATE_STREAM_RESPONSES` |
| Server override | `RUNCRATE_SERVER_ADDRESS` |

## Platforms

### Amazon Bedrock

**Provider name** `Bedrock`

[Terms](https://aws.amazon.com/service-terms/)

Select Bedrock in the source installer to install its dependencies and generate `bedrock-subtrans`.

- **Credentials and region.** Supply the AWS access key ID, secret access key, and region. The credentials need `bedrock:InvokeModel` for [translation requests](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html) and `bedrock:ListFoundationModels` for model discovery.
- **Model.** Choose a model your AWS account can access in the selected region. [Bedrock model access](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access-modify.html)

Set the AWS credentials and region listed below. The example uses a global inference profile ID. Use a profile or model ID available to your account in that region.

```sh
bedrock-subtrans --model "global.anthropic.claude-haiku-5-5" -l Spanish input.srt
```

| Setting | Environment variable | CLI flag |
| --- | --- | --- |
| AWS access key ID | `AWS_ACCESS_KEY_ID` | `-k` / `--accesskey` |
| AWS secret access key | `AWS_SECRET_ACCESS_KEY` | `-s` / `--secretkey` |
| AWS region | `AWS_REGION` | `-r` / `--region` |
| Model ID | N/A | `-m` / `--model` |

### OpenAI Azure

**Provider name** `Azure`

[Terms](https://www.microsoft.com/licensing/terms/en-US/product/MicrosoftAzure/MCA)

#### Set up the Azure resource

1. [Create an Azure OpenAI resource](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/how-to/create-resource) in an Azure subscription, or get access to one your organization already manages. Creating the resource and deploying models require Azure permissions.
2. [Deploy a chat model in Microsoft Foundry](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/deploy-foundry-models) using that resource. Check model availability and quota for your region and deployment type. Record the name you give the deployment, such as `subtitle-translation`.
3. In the Azure portal, open the resource’s **Keys and Endpoint** page. Copy the endpoint and one of the resource keys. LLM-Subtrans’s Azure provider requires key authentication, so the resource must allow it.

#### Configure LLM-Subtrans

Select **Azure** in **Provider Settings** and fill in the four fields below. For command-line use, set the corresponding environment variables or pass the flags.

| Setting | Value | Environment variable | CLI flag |
| --- | --- | --- | --- |
| API Key | A key from **Keys and Endpoint** for the same resource as the API Base | `AZURE_API_KEY` | `-k` / `--apikey` |
| API Base | The resource endpoint, for example `https://contoso-openai.openai.azure.com/`. LLM-Subtrans supplies the deployment path. | `AZURE_API_BASE` | `-b` / `--apibase` |
| API Version | A [version of the Azure OpenAI API](https://learn.microsoft.com/en-us/azure/foundry/openai/reference) supported by your deployment, for example `2024-10-21` | `AZURE_API_VERSION` | `-a` / `--apiversion` |
| Deployment Name | The name of the deployment in Foundry, such as `subtitle-translation` | `AZURE_DEPLOYMENT_NAME` | `--deploymentname` |

#### Windows PowerShell

**Install Azure support if it is missing**

```powershell
.\envsubtrans\Scripts\python.exe -m pip install -e ".[azure]"
```

**Generate the command and translate**

```powershell
.\scripts\generate-cmd.bat azure-subtrans
$env:AZURE_API_KEY = "YOUR_AZURE_RESOURCE_KEY"
.\azure-subtrans.cmd --apibase "https://contoso-openai.openai.azure.com/" --apiversion "2024-10-21" --deploymentname "subtitle-translation" -l Spanish input.srt
```

#### macOS or Linux

**Install Azure support if it is missing**

```sh
./envsubtrans/bin/python -m pip install -e ".[azure]"
```

**Generate the command and translate**

```sh
./scripts/generate-cmd.sh azure-subtrans
export AZURE_API_KEY="YOUR_AZURE_RESOURCE_KEY"
./azure-subtrans.sh --apibase "https://contoso-openai.openai.azure.com/" --apiversion "2024-10-21" --deploymentname "subtitle-translation" -l Spanish input.srt
```

## Custom Server

**Provider name** `Custom Server`

If you run the server locally, start it and load the model before connecting.

- **Server URL.** Include the port if needed. A local [LM Studio server](https://lmstudio.ai/docs/developer/openai-compat) might use `http://localhost:1234`.
- **Endpoint.** Use the path exposed by your server. Common paths are `/v1/chat/completions` for chat and `/v1/completions` for non-streaming text completions.
- **API key.** Enter a key if the server requires authentication.
- **Model ID.** Enter the model ID if the server expects one in the request.
- **Prompt template.** If you customize it, keep `{prompt}` where the subtitle batch belongs.

#### GUI setup

1. Select **Custom Server** in **Provider Settings** and enter the server details above.
2. Turn on **Supports Conversation** for a chat endpoint. LLM-Subtrans sends a list of messages with roles, such as `user` and `system`. For a text completion endpoint, turn it off to send one plain-text prompt.
3. Turn on **Supports System Messages** if you want translation instructions in a separate `system` message and your chat endpoint accepts that role. With the setting off, the instructions go in the `user` message.

#### Environment and command line

Pass `--server` to `llm-subtrans` to select Custom Server.

**Chat endpoint with instructions in the user message**

```sh
llm-subtrans --server http://localhost:1234 --endpoint /v1/chat/completions --chat -l Spanish input.srt
```

**Chat endpoint that accepts a separate system message**

```sh
llm-subtrans --server http://localhost:1234 --endpoint /v1/chat/completions --chat --systemmessages -l Spanish input.srt
```

**Text completion endpoint with a plain-text prompt**

```sh
llm-subtrans --server http://localhost:1234 --endpoint /v1/completions -l Spanish input.srt
```

| Setting | Environment variable | CLI flag |
| --- | --- | --- |
| Server address | `CUSTOM_SERVER_ADDRESS` | `-s` / `--server` |
| Endpoint path | `CUSTOM_ENDPOINT` | `-e` / `--endpoint` |
| API key | `CUSTOM_API_KEY` | `-k` / `--apikey` |
| Model ID | `CUSTOM_MODEL` | `-m` / `--model` |
| Prompt template | `CUSTOM_PROMPT_TEMPLATE` | N/A |
| Supports Conversation | `CUSTOM_SUPPORTS_CONVERSATION` | `--chat` |
| Supports System Messages | `CUSTOM_SUPPORTS_SYSTEM_MESSAGES` | `--systemmessages` |

## Batch translate a folder

Run `batch-translate` from the project folder. It runs [`scripts/batch-translate.py`](../scripts/batch-translate.py). Give it an input directory and an output directory.

```sh
batch-translate ./subtitles ./translated --provider Claude --model "claude-haiku-5-5" --language Spanish
```

- `--provider` takes the value shown on the **Provider name** line. For example, use `Claude` for [Anthropic](#anthropic). Quote names containing spaces.
- `--model` takes the exact model ID from the provider’s catalogue, where applicable.
- Set your provider’s credential environment variables. For providers that use a single API key, you can also pass `--apikey`.
