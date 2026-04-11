#!/usr/bin/env node
/**
 * Ollama MCP Server
 * Exposes local Ollama models as tools inside Claude Code.
 * Claude acts as orchestrator/brain; Qwen3 Coder does code generation.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';

const OLLAMA_BASE = process.env.OLLAMA_HOST ?? 'http://localhost:11434';
const DEFAULT_MODEL = process.env.OLLAMA_MODEL ?? 'qwen3-coder-next:q4_K_M';

const server = new Server(
  { name: 'ollama', version: '1.0.0' },
  { capabilities: { tools: {} } }
);

// --- Tool definitions ---
server.setRequestHandler(ListToolsRequestSchema, async () => ({
  tools: [
    {
      name: 'ollama_code',
      description:
        'Generate or edit code using the local Qwen3 Coder model. ' +
        'Use this when you need to write new functions, implement logic, ' +
        'or produce boilerplate. Pass the full task description and any ' +
        'relevant existing code as context. Returns raw model output.',
      inputSchema: {
        type: 'object',
        properties: {
          task: {
            type: 'string',
            description: 'Clear description of what code to write or change.',
          },
          context: {
            type: 'string',
            description:
              'Optional: existing file contents or surrounding code the model needs to see.',
          },
          model: {
            type: 'string',
            description: `Ollama model to use. Defaults to ${DEFAULT_MODEL}.`,
          },
        },
        required: ['task'],
      },
    },
    {
      name: 'ollama_ask',
      description:
        'Ask the local Qwen3 Coder model a question (not necessarily code). ' +
        'Useful for quick lookups or explanations without spending Claude tokens.',
      inputSchema: {
        type: 'object',
        properties: {
          question: { type: 'string' },
          model: { type: 'string' },
        },
        required: ['question'],
      },
    },
  ],
}));

// --- Tool execution ---
server.setRequestHandler(CallToolRequestSchema, async (req) => {
  const { name, arguments: args } = req.params;
  const model = args.model ?? DEFAULT_MODEL;

  let prompt;
  if (name === 'ollama_code') {
    prompt = args.context
      ? `${args.context}\n\n---\nTask: ${args.task}`
      : `Task: ${args.task}`;
  } else if (name === 'ollama_ask') {
    prompt = args.question;
  } else {
    return { content: [{ type: 'text', text: `Unknown tool: ${name}` }], isError: true };
  }

  try {
    const res = await fetch(`${OLLAMA_BASE}/api/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model, prompt, stream: false }),
    });

    if (!res.ok) {
      const err = await res.text();
      return {
        content: [{ type: 'text', text: `Ollama error ${res.status}: ${err}` }],
        isError: true,
      };
    }

    const data = await res.json();
    return { content: [{ type: 'text', text: data.response }] };
  } catch (err) {
    return {
      content: [{ type: 'text', text: `Failed to reach Ollama at ${OLLAMA_BASE}: ${err.message}` }],
      isError: true,
    };
  }
});

// --- Start ---
const transport = new StdioServerTransport();
await server.connect(transport);
