import AppKit
import Foundation

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let picker = NSOpenPanel()
let args = CommandLine.arguments
let english = args.dropFirst().first == "en"
let after = args.last == "after"
picker.message = english ? (after ? "Select the revised project" : "Select the original project") : (after ? "请选择修改后的项目文件夹" : "请选择修改前的项目文件夹")
if args.last == "project" { picker.message = english ? "Choose a project folder" : "请选择项目文件夹" }
picker.prompt = english ? "Select folder" : "选择文件夹"
picker.canChooseFiles = false
picker.canChooseDirectories = true
picker.canCreateDirectories = false
picker.allowsMultipleSelection = false
picker.resolvesAliases = false
if #available(macOS 14, *) { app.activate() } else { app.activate(ignoringOtherApps: true) }
if picker.runModal() == .OK, let url = picker.url {
    FileHandle.standardOutput.write(Data(url.path.utf8))
}
