/**
 * The columns of the sales board, and which column a deal or lead belongs in
 */
import type { DealStage } from '@/types';
import type { PipelineStage } from '../services/deal.service';

export interface BoardColumn {
  key: DealStage;
  label: string;
  color: string;
  /** The pipeline's stage that the column shows. Without one, the server creates it when a lead is moved there. */
  stageId?: number;
}

/** What says where a deal or lead is. Only deals have the key of their stage. */
interface BoardItem {
  stage?: DealStage;
  stage_id?: number | null;
  stage_name?: string | null;
}

// Lost deals and leads aren't on the board
const COLUMNS: BoardColumn[] = [
  { key: 'lead', label: 'Lead', color: 'blue' },
  { key: 'qualified', label: 'Qualified', color: 'cyan' },
  { key: 'proposal', label: 'Proposal', color: 'purple' },
  { key: 'negotiation', label: 'Negotiation', color: 'orange' },
  { key: 'closed-won', label: 'Closed Won', color: 'green' },
];

const normalize = (name: string) => name.toLowerCase().trim().replace(/[\s_]+/g, '-');

const hasSameName = (name: string, { key }: BoardColumn) =>
  normalize(name) === key || (key === 'lead' && normalize(name) === 'new');

const hasSimilarName = (name: string, { key }: BoardColumn) =>
  !!name.trim() && (normalize(name).includes(key) || key.includes(normalize(name)));

/**
 * Get the columns of the board with the stages of a pipeline: each column shows the stage
 * with its name, or else with a similar one, or else the stage at its position.
 */
export function getBoardColumns(pipelineStages: PipelineStage[]): BoardColumn[] {
  const stages = pipelineStages.filter((stage) => !stage.is_closed_lost);
  const found = new Map<DealStage, PipelineStage>();
  const isFree = (stage?: PipelineStage) => !!stage && ![...found.values()].includes(stage);

  const fill = (findStage: (column: BoardColumn, index: number) => PipelineStage | undefined) =>
    COLUMNS.forEach((column, index) => {
      const stage = found.has(column.key) ? undefined : findStage(column, index);
      if (stage) found.set(column.key, stage);
    });

  // In this order for all columns, or else "Unqualified" could take the place of "Qualified"
  fill((column) => stages.find((stage) => isFree(stage) && hasSameName(stage.name, column)));
  fill((column) => stages.find((stage) => isFree(stage) && hasSimilarName(stage.name, column)));
  fill((_, index) => (isFree(stages[index]) ? stages[index] : undefined));

  return COLUMNS.map((column) => {
    const stage = found.get(column.key);
    return stage ? { ...column, label: stage.name, stageId: stage.id } : column;
  });
}

/**
 * Find the column of a deal or lead. There is none for lost ones and for leads in
 * a stage that the board doesn't show.
 */
export function findColumn(item: BoardItem, columns: BoardColumn[]): BoardColumn | undefined {
  const name = item.stage_name ?? '';
  if (!item.stage_id && !name) {
    return columns.find((column) => column.key === (item.stage ?? 'lead'));
  }
  return (
    columns.find((column) => column.stageId && column.stageId === item.stage_id) ??
    // It may be in the stage of another pipeline
    columns.find((column) => hasSameName(name, column)) ??
    columns.find((column) => hasSimilarName(name, column)) ??
    columns.find((column) => column.key === item.stage)
  );
}
