/**
 * State Manager with JSON Patch (RFC 6902) support
 *
 * Handles state snapshots and incremental updates via JSON Patch operations.
 * Used for AG-UI protocol state management.
 */

export interface JsonPatchOperation {
  op: "add" | "remove" | "replace" | "move" | "copy" | "test";
  path: string;
  value?: any;
  from?: string; // For move/copy operations
}

/**
 * Apply a JSON Patch operation to an object
 * Implements RFC 6902: https://tools.ietf.org/html/rfc6902
 */
export function applyPatch<T extends Record<string, any>>(
  obj: T,
  patch: JsonPatchOperation[],
): T {
  // Create a deep clone to avoid mutation
  const result = JSON.parse(JSON.stringify(obj));

  for (const operation of patch) {
    applyOperation(result, operation);
  }

  return result;
}

/**
 * Apply a single JSON Patch operation
 */
function applyOperation(obj: any, operation: JsonPatchOperation): void {
  const { op, path, value, from } = operation;
  const pathParts = parsePath(path);

  switch (op) {
    case "add":
      setValue(obj, pathParts, value);
      break;

    case "remove":
      removeValue(obj, pathParts);
      break;

    case "replace":
      setValue(obj, pathParts, value);
      break;

    case "move":
      if (!from) throw new Error('move operation requires "from" field');
      const fromParts = parsePath(from);
      const movedValue = getValue(obj, fromParts);
      removeValue(obj, fromParts);
      setValue(obj, pathParts, movedValue);
      break;

    case "copy":
      if (!from) throw new Error('copy operation requires "from" field');
      const fromPartsCopy = parsePath(from);
      const copiedValue = getValue(obj, fromPartsCopy);
      setValue(obj, pathParts, copiedValue);
      break;

    case "test":
      const currentValue = getValue(obj, pathParts);
      if (JSON.stringify(currentValue) !== JSON.stringify(value)) {
        throw new Error(`Test operation failed at path: ${path}`);
      }
      break;

    default:
      throw new Error(`Unknown operation: ${op}`);
  }
}

/**
 * Parse JSON Pointer path into array of keys
 * RFC 6901: https://tools.ietf.org/html/rfc6901
 */
function parsePath(path: string): string[] {
  if (!path.startsWith("/")) {
    throw new Error(`Invalid path: ${path}. Must start with "/"`);
  }

  if (path === "/") {
    return [];
  }

  return path
    .slice(1) // Remove leading /
    .split("/")
    .map((part) => part.replace(/~1/g, "/").replace(/~0/g, "~")); // Unescape special chars
}

/**
 * Get value at path
 */
function getValue(obj: any, pathParts: string[]): any {
  let current = obj;

  for (const part of pathParts) {
    if (current === null || current === undefined) {
      throw new Error(`Cannot access property "${part}" of ${current}`);
    }

    if (Array.isArray(current)) {
      const index = part === "-" ? current.length : parseInt(part, 10);
      if (isNaN(index) || index < 0 || index > current.length) {
        throw new Error(`Invalid array index: ${part}`);
      }
      current = current[index];
    } else if (typeof current === "object") {
      current = current[part];
    } else {
      throw new Error(`Cannot access property "${part}" of non-object`);
    }
  }

  return current;
}

/**
 * Set value at path
 */
function setValue(obj: any, pathParts: string[], value: any): void {
  if (pathParts.length === 0) {
    throw new Error("Cannot replace root object");
  }

  let current = obj;
  const lastPart = pathParts[pathParts.length - 1];
  const parentParts = pathParts.slice(0, -1);

  // Navigate to parent
  for (const part of parentParts) {
    if (current[part] === undefined) {
      // Create intermediate objects/arrays as needed
      const nextPart = pathParts[pathParts.indexOf(part) + 1];
      current[part] = /^\d+$/.test(nextPart) ? [] : {};
    }
    current = current[part];
  }

  // Set the value
  if (Array.isArray(current)) {
    const index = lastPart === "-" ? current.length : parseInt(lastPart, 10);
    if (isNaN(index) || index < 0) {
      throw new Error(`Invalid array index: ${lastPart}`);
    }
    if (index === current.length) {
      current.push(value);
    } else {
      current[index] = value;
    }
  } else {
    current[lastPart] = value;
  }
}

/**
 * Remove value at path
 */
function removeValue(obj: any, pathParts: string[]): void {
  if (pathParts.length === 0) {
    throw new Error("Cannot remove root object");
  }

  let current = obj;
  const lastPart = pathParts[pathParts.length - 1];
  const parentParts = pathParts.slice(0, -1);

  // Navigate to parent
  for (const part of parentParts) {
    if (current[part] === undefined) {
      return; // Path doesn't exist, nothing to remove
    }
    current = current[part];
  }

  // Remove the value
  if (Array.isArray(current)) {
    const index = parseInt(lastPart, 10);
    if (!isNaN(index) && index >= 0 && index < current.length) {
      current.splice(index, 1);
    }
  } else if (typeof current === "object") {
    delete current[lastPart];
  }
}

/**
 * Create a JSON Patch for a form field update
 */
export function createFormFieldPatch(
  fieldName: string,
  value: any,
  filled: boolean = true,
): JsonPatchOperation[] {
  return [
    {
      op: "replace",
      path: `/form_data/${fieldName}/value`,
      value: value,
    },
    {
      op: "replace",
      path: `/form_data/${fieldName}/filled`,
      value: filled,
    },
  ];
}

/**
 * Create a JSON Patch for conversation stage update
 */
export function createStagePatch(stage: string): JsonPatchOperation[] {
  return [
    {
      op: "replace",
      path: "/conversation/stage",
      value: stage,
    },
  ];
}

/**
 * Create a JSON Patch for UI state update
 */
export function createUiPatch(
  showConfirmButton: boolean,
  submissionReady: boolean,
): JsonPatchOperation[] {
  return [
    {
      op: "replace",
      path: "/ui/show_confirm_button",
      value: showConfirmButton,
    },
    {
      op: "replace",
      path: "/ui/submission_ready",
      value: submissionReady,
    },
  ];
}
