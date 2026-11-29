/* A field script owns the player lock; this task owns only the native modal.
 * Deferring the first attempt also makes failed-open resume happen strictly
 * after the script has reached waitstate. */
#include "global.h"
#include "event_data.h"
#include "script.h"
#include "task.h"

int CtrBottom_OpenWardrobe(void);
int CtrBottom_WardrobeIsOpen(void);
int CtrBottom_OpenWardrobeStyle(u16 style);

static void Task_BoutiqueWardrobe(u8 taskId)
{
    if (gTasks[taskId].data[0] == 0)
    {
        gTasks[taskId].data[0] = 1;
        return;
    }
    if (gTasks[taskId].data[0] == 1)
    {
        gTasks[taskId].data[0] = 2;
        if (gTasks[taskId].data[1] < 0 ? CtrBottom_OpenWardrobe()
                : CtrBottom_OpenWardrobeStyle((u16)gTasks[taskId].data[1]))
            return;
    }
    else if (CtrBottom_WardrobeIsOpen())
        return;

    DestroyTask(taskId);
    ScriptContext_Enable();
}

static u16 QueueBoutiqueWardrobe(s16 style)
{
    if (FuncIsActiveTask(Task_BoutiqueWardrobe))
        return FALSE;
    u8 taskId = CreateTask(Task_BoutiqueWardrobe, 8);
    /* Emerald returns0 when the task pool is full, so TASK_NONE alone does
     * not detect failure. FindTaskIdByFunc uses the bridge's raw active flag. */
    if (taskId >= NUM_TASKS || gTasks[taskId].func != Task_BoutiqueWardrobe
        || FindTaskIdByFunc(Task_BoutiqueWardrobe) != taskId)
        return FALSE;
    gTasks[taskId].data[0] = 0;
    gTasks[taskId].data[1] = style;
    return TRUE;
}

u16 Port_OpenBoutiqueWardrobe(void)
{
    return QueueBoutiqueWardrobe(-1);
}

u16 Port_PreviewBoutiqueStyle(void)
{
    u16 style = gSpecialVar_0x8004;
    if (style >= 4)
        return FALSE;
    return QueueBoutiqueWardrobe((s16)style);
}
