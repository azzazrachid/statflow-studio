import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useReactFlow,
  type NodeTypes,
  type OnConnectEnd,
} from "@xyflow/react";
import { Workflow as WorkflowIcon } from "lucide-react";
import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useWorkflow } from "../store/workflow";
import { FlowNode } from "./FlowNode";
import { useDock } from "../store/dock";
import { DND_MIME } from "./Palette";

const nodeTypes: NodeTypes = { statflow: FlowNode };
const MINIMAP_FROM = 6;

export function Canvas({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const { screenToFlowPosition, fitView, getNode, setCenter, getZoom } = useReactFlow();
  const fitTick = useWorkflow((s) => s.fitTick);
  // a node reference clicked in the assistant, or "Go to node" in Issues: select it and bring it into view
  const centre = useDock((s) => s.centre);
  useEffect(() => {
    if (!centre) return;
    const n = getNode(centre.id);
    if (!n) return;
    useWorkflow.getState().select(centre.id);
    const w = n.measured?.width ?? 220;
    const h = n.measured?.height ?? 120;
    void setCenter(n.position.x + w / 2, n.position.y + h / 2, {
      zoom: Math.max(getZoom(), 0.9),
      duration: 300,
    });
  }, [centre, getNode, setCenter, getZoom]);
  useEffect(() => {
    if (!fitTick) return;
    // wait one frame so React Flow has measured the new nodes
    const id = requestAnimationFrame(() => void fitView({ maxZoom: 1, padding: 0.2, duration: 300 }));
    return () => cancelAnimationFrame(id);
  }, [fitTick, fitView]);
  const nodes = useWorkflow((s) => s.nodes);
  const edges = useWorkflow((s) => s.edges);
  const onNodesChange = useWorkflow((s) => s.onNodesChange);
  const onEdgesChange = useWorkflow((s) => s.onEdgesChange);
  const onConnect = useWorkflow((s) => s.onConnect);
  const isValidConnection = useWorkflow((s) => s.isValidConnection);
  const addNode = useWorkflow((s) => s.addNode);
  const select = useWorkflow((s) => s.select);
  const connectionProblem = useWorkflow((s) => s.connectionProblem);
  const toast = useWorkflow((s) => s.toast);

  // a refused connection says why (types differ, loop…) instead of silently snapping back (brief §5.4)
  const onConnectEnd: OnConnectEnd = useCallback(
    (_e, state) => {
      if (state.isValid !== false || !state.fromHandle || !state.toHandle) return;
      const fromSource = state.fromHandle.type === "source";
      const [src, tgt] = fromSource ? [state.fromHandle, state.toHandle] : [state.toHandle, state.fromHandle];
      const problem = connectionProblem({
        source: src.nodeId,
        sourceHandle: src.id ?? null,
        target: tgt.nodeId,
        targetHandle: tgt.id ?? null,
      });
      if (!problem) return;
      const values = Object.fromEntries(
        Object.entries(problem.values ?? {}).map(([k, v]) => [k, t(`node.types.${v}`, { defaultValue: v })]),
      );
      toast({ kind: "info", message: t(problem.key, values) });
    },
    [connectionProblem, toast, t],
  );

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      const type = e.dataTransfer.getData(DND_MIME);
      if (!type) return; // files are handled by the window-level drop zone
      e.preventDefault();
      e.stopPropagation();
      addNode(type, { position: screenToFlowPosition({ x: e.clientX, y: e.clientY }) });
    },
    [addNode, screenToFlowPosition],
  );

  return (
    // the canvas keeps a left-to-right data flow in every language; node text follows the UI direction
    <div className="relative h-full w-full" dir="ltr" onDrop={onDrop} onDragOver={(e) => e.preventDefault()}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        isValidConnection={isValidConnection}
        onConnectEnd={onConnectEnd}
        onPaneClick={() => select(null)}
        onNodeDoubleClick={(_, n) => useWorkflow.getState().openCode(n.id)}
        zoomOnDoubleClick={false}
        forceColorMode={dark ? "dark" : "light"}
        snapToGrid
        snapGrid={[8, 8]}
        fitView
        fitViewOptions={{ maxZoom: 1, padding: 0.3 }}
        deleteKeyCode={["Delete", "Backspace"]}
        defaultEdgeOptions={{ animated: false }}
      >
        <Background gap={16} />
        <Controls showInteractive={false} />
        {/* the minimap helps on large workflows; on small ones it only hides nodes */}
        {nodes.length >= MINIMAP_FROM && <MiniMap pannable zoomable className="!hidden md:!block" />}
      </ReactFlow>
      {nodes.length === 0 && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
          <div className="text-center text-muted" dir="auto">
            <WorkflowIcon size={36} className="mx-auto mb-2 opacity-60" aria-hidden />
            <p className="font-semibold">{t("canvas.empty")}</p>
            <p className="text-sm">{t("canvas.emptyHint")}</p>
          </div>
        </div>
      )}
    </div>
  );
}
