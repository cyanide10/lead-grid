package too.good.crm.features.sales

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import too.good.crm.data.model.PipelineStage

/**
 * Stage Configuration: a column of the sales board
 * 
 * @param id The pipeline's stage that the column shows. Without one, the server creates it
 * when a lead is moved there.
 */
data class StageConfig(
    val id: Int? = null,
    val key: String,
    val label: String,
    val color: Color,
    val icon: ImageVector
)

// Lost deals and leads aren't on the board
private val DEFAULT_STAGES = listOf(
    StageConfig(key = "lead", label = "Lead", color = Color(0xFF2196F3), icon = Icons.Default.TrendingUp),
    StageConfig(key = "qualified", label = "Qualified", color = Color(0xFF00BCD4), icon = Icons.Default.CheckCircle),
    StageConfig(key = "proposal", label = "Proposal", color = Color(0xFF9C27B0), icon = Icons.Default.Description),
    StageConfig(key = "negotiation", label = "Negotiation", color = Color(0xFFFF9800), icon = Icons.Default.Handshake),
    StageConfig(key = "closed-won", label = "Closed Won", color = Color(0xFF4CAF50), icon = Icons.Default.EmojiEvents)
)

private fun normalize(name: String) = name.lowercase().trim().replace(Regex("[\\s_]+"), "-")

private fun StageConfig.hasSameName(name: String) =
    normalize(name) == key || (key == "lead" && normalize(name) == "new")

private fun StageConfig.hasSimilarName(name: String) =
    name.isNotBlank() && (key in normalize(name) || normalize(name) in key)

/**
 * Get the columns of the board with the stages of a pipeline: each column shows the stage
 * with its name, or else with a similar one, or else the stage at its position.
 * 
 * Matches web frontend: web-frontend/src/features/deals/utils/salesBoard.ts
 */
fun getBoardColumns(pipelineStages: List<PipelineStage>): List<StageConfig> {
    val stages = pipelineStages.filter { !it.isClosedLost }
    val found = mutableMapOf<String, PipelineStage>()
    
    fun fill(findStage: (StageConfig, Int, List<PipelineStage>) -> PipelineStage?) {
        DEFAULT_STAGES.forEachIndexed { index, column ->
            if (column.key !in found) {
                val free = stages.filter { it !in found.values }
                findStage(column, index, free)?.let { found[column.key] = it }
            }
        }
    }
    
    // In this order for all columns, or else "Unqualified" could take the place of "Qualified"
    fill { column, _, free -> free.find { column.hasSameName(it.name) } }
    fill { column, _, free -> free.find { column.hasSimilarName(it.name) } }
    fill { _, index, free -> stages.getOrNull(index)?.takeIf { it in free } }
    
    return DEFAULT_STAGES.map { column ->
        found[column.key]?.let { column.copy(id = it.id, label = it.name) } ?: column
    }
}

/**
 * Find the column of a deal or lead by its stage. There is none for lost ones and for
 * leads in a stage that the board doesn't show.
 */
fun findColumn(columns: List<StageConfig>, stageId: Int?, stageName: String?, stageKey: String? = null): StageConfig? {
    if (stageId == null && stageName.isNullOrEmpty()) {
        return columns.find { it.key == (stageKey ?: "lead") }
    }
    val name = stageName.orEmpty()
    return columns.find { it.id != null && it.id == stageId }
        // It may be in the stage of another pipeline
        ?: columns.find { it.hasSameName(name) }
        ?: columns.find { it.hasSimilarName(name) }
        ?: columns.find { it.key == stageKey }
}
