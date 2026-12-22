import * as vscode from "vscode";
import { DebugManager } from "./debugmanager";
import { LanguageClientsManager } from "./languageclientsmanger";
import { PythonManager } from "./pythonmanger";
import { TestControllerManager } from "./testcontrollermanager";
import { KeywordsTreeViewProvider } from "./keywordsTreeViewProvider";
import { LanguageToolsManager } from "./languageToolsManager";
import { LanguageModelToolsManager } from "./languageModelToolsManager";
import { ChatPluginsManager } from "./chatPluginsManager";
import { NotebookManager } from "./notebook";
import { DocumentationViewerManager } from "./documentationViewer";
import { DocumentationBookmarks } from "./documentationViewerBookmarks";
import { DocumentationBookmarksView } from "./documentationBookmarksView";
import { createExtendMarkdownIt } from "./markdownHighlighting";
import { TerminalPythonManager } from "./terminalPython";
import path from "path";

class TerminalLink extends vscode.TerminalLink {
  constructor(
    public path: string,
    startIndex: number,
    length: number,
    tooltip?: string,
  ) {
    super(startIndex, length, tooltip);
  }
}

let languageClientManger: LanguageClientsManager;

function getDocTheme(): string {
  switch (vscode.window.activeColorTheme.kind) {
    case vscode.ColorThemeKind.Dark:
    case vscode.ColorThemeKind.HighContrast:
      return "dark";
    case vscode.ColorThemeKind.Light:
    case vscode.ColorThemeKind.HighContrastLight:
    default:
      return "light";
  }
}

interface RobotCodeExports {
  // the markdown-it plugin that VS Code's Markdown extension asks for, see `markdown.markdownItPlugins`
  extendMarkdownIt: ReturnType<typeof createExtendMarkdownIt>;
}

export async function activateAsync(context: vscode.ExtensionContext): Promise<RobotCodeExports> {
  const outputChannel = vscode.window.createOutputChannel("RobotCode");

  outputChannel.appendLine("Activate RobotCode Extension.");

  const currentVersion = context.extension.packageJSON.version as string;
  const previousVersion = context.globalState.get<string>("robotcode.lastVersion");
  // dev builds have a patch number of 100000 or more, see VSCODE_DEV_BUILD_BLOCK in scripts/tools.py
  const isDevBuild = Number(currentVersion.split(".")[2]) >= 100000;
  // A new release is announced, and noted, once RobotCode takes up a folder, so that a window without a Robot Framework
  // project does not swallow it; anything else is noted now.
  const announceRelease =
    previousVersion !== currentVersion &&
    !isDevBuild &&
    vscode.workspace.getConfiguration("robotcode").get<boolean>("showWhatsNewOnUpdate", true);

  if (!announceRelease) context.globalState.update("robotcode.lastVersion", currentVersion);

  context.subscriptions.push(
    vscode.commands.registerCommand("robotcode.showWhatsNew", async () => {
      await vscode.commands.executeCommand("simpleBrowser.api.open", "https://robotcode.io/news/latest/", {
        preserveFocus: false,
        viewColumn: vscode.ViewColumn.Active,
      });
    }),
    vscode.commands.registerCommand("robotcode.testWhatsNew", async () => {
      const action = await vscode.window.showQuickPick(
        [
          { label: "Set to 0.0.0", description: "Simulate upgrade from old version" },
          { label: "Delete", description: "Remove stored version (simulate fresh install)" },
        ],
        { placeHolder: "Choose how to reset robotcode.lastVersion" },
      );
      if (action) {
        await context.globalState.update("robotcode.lastVersion", action.label === "Delete" ? undefined : "0.0.0");
        vscode.window.showInformationMessage(
          `robotcode.lastVersion ${action.label === "Delete" ? "deleted" : "set to 0.0.0"}. Reload window to see notification.`,
        );
      }
    }),
  );

  const pythonManager = new PythonManager(context, outputChannel);

  languageClientManger = new LanguageClientsManager(context, pythonManager, outputChannel);

  if (announceRelease) {
    const announcement = languageClientManger.onDidTakeUpFolder(() => {
      announcement.dispose();
      context.globalState.update("robotcode.lastVersion", currentVersion);
      vscode.window
        .showInformationMessage(
          `RobotCode has been updated to v${currentVersion}. Want to know what's new? Click below to see all the latest changes and improvements.`,
          "What's New?",
        )
        .then(async (action) => {
          if (action === "What's New?") {
            await vscode.commands.executeCommand("robotcode.showWhatsNew");
          }
        });
    });
    context.subscriptions.push(announcement);
  }

  const debugManager = new DebugManager(context, pythonManager, languageClientManger, outputChannel);

  const testControllerManger = new TestControllerManager(context, languageClientManger, debugManager, outputChannel);

  const documentationBookmarks = new DocumentationBookmarks(context.globalState, context.workspaceState);
  void documentationBookmarks.createDefaults();

  context.subscriptions.push(
    pythonManager,
    languageClientManger,
    debugManager,
    testControllerManger,
    new LanguageToolsManager(context, languageClientManger, pythonManager, testControllerManger, outputChannel),
    new LanguageModelToolsManager(context, languageClientManger, outputChannel),
    new ChatPluginsManager(context, outputChannel),
    new NotebookManager(context, pythonManager, languageClientManger, outputChannel),
    documentationBookmarks,
    new DocumentationViewerManager(context, pythonManager, languageClientManger, documentationBookmarks),
    new DocumentationBookmarksView(documentationBookmarks),
    vscode.commands.registerCommand("robotcode.showDocumentation", async (url: string) => {
      if (url.indexOf("&theme=%24%7Btheme%7D") > 0) {
        url = url.replace("%24%7Btheme%7D", getDocTheme());
      }
      const uri = vscode.Uri.parse(url);
      const external_uri = await vscode.env.asExternalUri(uri);
      const target = external_uri.with({ path: uri.path, fragment: uri.fragment, query: uri.query });

      // Desktop VS Code has an integrated browser, VS Code for the Web has not.
      if ((await vscode.commands.getCommands(true)).includes("workbench.action.browser.open")) {
        await vscode.commands.executeCommand("workbench.action.browser.open", {
          url: target.toString(true),
          openToSide: true,
          reuseUrlFilter: `${target.scheme}://${target.authority}/**`,
        });
        return;
      }

      await vscode.commands.executeCommand("simpleBrowser.api.open", target.toString(true), {
        preserveFocus: true,
        viewColumn: vscode.ViewColumn.Beside,
        preview: true,
      });
    }),
    vscode.commands.registerCommand(
      "_robotcode.codeActionShowDocumentSelectAndRename",
      async (
        uri: string,
        pos: { start: { line: number; character: number }; end: { line: number; character: number } },
        rename: boolean = true,
      ) => {
        const doc = vscode.workspace.textDocuments.find((d) => d.uri.toString() === uri);
        if (doc) {
          const editor = await vscode.window.showTextDocument(doc, undefined, false);
          editor.selection = new vscode.Selection(
            new vscode.Position(pos.end.line, pos.end.character),
            new vscode.Position(pos.start.line, pos.start.character),
          );
          if (rename) {
            await vscode.commands.executeCommand(
              "editor.action.rename",
              doc.uri,
              new vscode.Position(pos.start.line, pos.start.character),
            );
          }
        }
      },
    ),
    vscode.window.registerTerminalLinkProvider({
      provideTerminalLinks(terminalContext: vscode.TerminalLinkContext, _token: vscode.CancellationToken) {
        const line = terminalContext.line.trimEnd();

        if ((line.startsWith("Log:") || line.startsWith("Report:")) && line.endsWith("html")) {
          const result = /(Log|Report):\s*(?<link>\S.*)/.exec(line)?.groups?.link;

          if (result) {
            return [
              new TerminalLink(
                result,
                line.indexOf(result),
                result.length,
                line.startsWith("Log:") ? "Open log." : "Open report.",
              ),
            ];
          }
        }

        return [];
      },
      async handleTerminalLink(link: TerminalLink) {
        await languageClientManger.openOutputFile(vscode.Uri.file(link.path));
      },
    }),

    new KeywordsTreeViewProvider(context, languageClientManger, outputChannel),

    vscode.workspace.onDidChangeConfiguration(async (event) => {
      const affectedFolders = new Set<vscode.Uri>();

      for (const s of [
        "robotcode.extraArgs",
        "robotcode.profiles",
        "robotcode.python",
        "robotcode.languageServer",
        "robotcode.robot",
        "robotcode.robocop",
        "robotcode.analysis",
        "robotcode.workspace",
        "robotcode.documentationServer",
        "robotcode.completion",
        "robotcode.inlayHints",
        "robotcode.experimental",
        "robotcode.disableExtension",
      ]) {
        for (const ws of vscode.workspace.workspaceFolders ?? []) {
          // a folder that RobotCode has taken up restarts, a project that it has not, as one switched on again, is
          // taken up; any other folder stays quiet
          if (
            event.affectsConfiguration(s, ws) &&
            (languageClientManger.isTakenUp(ws) || languageClientManger.isKnownRobotProject(ws))
          ) {
            affectedFolders.add(ws.uri);
          }
        }
      }

      for (const uri of affectedFolders) {
        setTimeout(async () => {
          await languageClientManger.restart(uri);
        }, 1000);
      }
    }),
  );

  const collection = context.environmentVariableCollection;
  collection.description = new vscode.MarkdownString("RobotCode specific variables.");

  collection.clear();

  const pathSeparator = process.platform === "win32" ? ";" : ":";
  const scriptsDir = context.asAbsolutePath(path.join("bundled", "scripts"));

  collection.append("PATH", `${pathSeparator}${scriptsDir}`, {
    applyAtShellIntegration: true,
  });

  collection.replace("ROBOTCODE_DISABLE_ANSI_LINKS", "1");
  collection.replace("ROBOTCODE_BUNDLED_ROBOTCODE_MAIN", pythonManager.robotCodeMain);

  if (context.storageUri) {
    collection.replace("ROBOTCODE_CACHE_DIR", context.storageUri.fsPath);
  }

  context.subscriptions.push(new TerminalPythonManager(collection, pythonManager, outputChannel));

  languageClientManger.refresh();

  return {
    extendMarkdownIt: createExtendMarkdownIt(
      context.asAbsolutePath(path.join("syntaxes", "robotframework.tmLanguage.json")),
      outputChannel,
    ),
  };
}

function displayProgress<R>(promise: Promise<R>): Thenable<R> {
  const progressOptions: vscode.ProgressOptions = {
    location: vscode.ProgressLocation.Window,
    title: "$(robotcode-robot) loading ...",
  };
  return vscode.window.withProgress(progressOptions, () => promise);
}

export async function activate(context: vscode.ExtensionContext): Promise<RobotCodeExports> {
  return displayProgress(activateAsync(context));
}

export async function deactivate(): Promise<void> {
  await languageClientManger.stopAllClients();
}
