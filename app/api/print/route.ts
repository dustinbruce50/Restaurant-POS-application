import { execFile } from "node:child_process"
import { resolve } from "node:path"
import { promisify } from "node:util"

export const runtime = "nodejs"

const runFile = promisify(execFile)

/**
 * API endpoint for calling python functions in /printers
 */

export async function POST(request: Request) {
  /**
   * function to call  dummy printer python script and return the png output
   * Verifies sent data is JSON
   * then runs the python file with the receipt data as an argument
   */
  let body: { receipt?: unknown } | null

  try {
    body = await request.json()
  } catch {
    return Response.json({ error: "Invalid JSON" }, { status: 400 })
  }

  const receipt = body?.receipt
  if (typeof receipt !== "string" || !receipt.trim() || receipt.length > 10_000) {
    return Response.json(
      { error: "Receipt must be a non-empty string of up to 10,000 characters" },
      { status: 400 },
    )
  }

  const python = resolve(".venv/bin/python")
  const script = resolve("app/api/print/dummy-printer.py")
  
  try {
    const { stdout } = await runFile(python, [script, `--receipt=${receipt}`], {
      encoding: 'buffer',
      timeout: 5_000,
    })
    return new Response(new Uint8Array(stdout), {
      headers: {
        "Content-Type": "image/png",
      },
    })
  } catch (error) {
    console.error("Dummy printer failed", error)
    return Response.json({ error: "Dummy printer failed", stdout: error instanceof Error ? error.message : String(error) }, { status: 500 })
  }
}