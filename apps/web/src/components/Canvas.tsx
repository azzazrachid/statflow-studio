import { Background, Controls, MiniMap, ReactFlow, useReactFlow, type NodeTypes } from "@xyflow/react";
import { Workflow as WorkflowIcon } from "lucide-react";
import { useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useWorkflow } from "../store/workflow";
import { FlowNode } from "./FlowNode";
import { DND_MIME } from "./Palette";

const nodeTypes: NodeTypes = { statflow: FlowNode };

export function Canvas({ dark }: { dark: boolean }) {
  const { t } = useTranslation();
  const { screenToFlowPosition, fitView } = useReactFlow();
  const fitTick = useWorkflow((s) => s.fitTick);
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
        onPaneClick={() => select(null)}
        forceColorMode={dark ? "dark" : "light"}
        snapToGrid
        snapGrid={[8, 8]}
        fitView
        fitViewOptions={{ maxZoom: 1, padding: 0.3 }}
        deleteKeyCode={["Delete", "Backspace"]}
        proOptions={{ hideAttribution: true }}
        defaultEdgeOptions={{ animated: false }}
      >
        <Background gap={16} />
        <Controls showInteractive={false} />
        <MiniMap pannable zoomable className="!hidden md:!block" />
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
