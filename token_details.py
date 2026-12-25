"""Show Claude API token details for a prompt.

  python token_details.py "Hello Claude"           # count input tokens only (free)
  python token_details.py "Hello Claude" --send    # send it too, show full usage (billed)
  python token_details.py --file notes.txt         # read the prompt from a file
"""

import argparse
import getpass
import os
import sys

import anthropic

DEFAULT_MODEL = "claude-opus-5-6"


def count_input(client, model, prompt):
    result = client.messages.count_tokens(
        model=model, messages=[{"role": "user", "content": prompt}]
    )
    print(f"Model:                {model}")
    print(f"Input tokens (count): {result.input_tokens}")


def send(client, model, prompt):
    # If a safety classifier declines the request, "fallbacks" lets the API
    # retry it on another model within the same call.
    with client.beta.messages.stream(
        model=model,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        print("\n--- Reply ---")
        for text in stream.text_stream:
            print(text, end="", flush=True)
        message = stream.get_final_message()

    usage = message.usage
    details = usage.output_tokens_details
    print("\n\n--- Token usage ---")
    print(f"Answered by:          {message.model}")
    print(f"Stop reason:          {message.stop_reason}")
    print(f"Input tokens:         {usage.input_tokens}")
    print(f"Cache write tokens:   {usage.cache_creation_input_tokens or 0}")
    print(f"Cache read tokens:    {usage.cache_read_input_tokens or 0}")
    print(f"Output tokens:        {usage.output_tokens}")
    if details:
        print(f"  of which thinking:  {details.thinking_tokens}")


def main():
    parser = argparse.ArgumentParser(description="Show Claude API token details.")
    parser.add_argument("prompt", nargs="?", help="text to measure")
    parser.add_argument("--file", help="read the prompt from a text file")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--send", action="store_true", help="also send the prompt (billed)")
    args = parser.parse_args()

    if args.file:
        try:
            with open(args.file, encoding="utf-8") as f:
                prompt = f.read()
        except (OSError, UnicodeDecodeError) as e:
            sys.exit(f"Could not read {args.file}: {e}")
    else:
        prompt = args.prompt or input("Prompt: ")
    if not prompt.strip():
        sys.exit("The prompt is empty.")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = getpass.getpass("Anthropic API key (hidden): ").strip()
    client = anthropic.Anthropic()

    try:
        count_input(client, args.model, prompt)
        if args.send:
            send(client, args.model, prompt)
    except anthropic.AuthenticationError:
        sys.exit("The API key was rejected. Check it at https://platform.claude.com")
    except anthropic.NotFoundError:
        sys.exit(f"Model not found: {args.model}")
    except anthropic.RateLimitError:
        sys.exit("Rate limit reached. Wait a little and try again.")
    except anthropic.APIStatusError as e:
        sys.exit(f"API error {e.status_code}: {e.message}")
    except anthropic.APIConnectionError:
        sys.exit("Could not reach the API. Check your internet connection.")


if __name__ == "__main__":
    main()
