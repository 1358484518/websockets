#include "DummyItemDelegate.h"
#include "DummyTableModel.h"

#include <QApplication>
#include <QComboBox>
#include <QPainter>
#include <QStyle>

DummyItemDelegate::DummyItemDelegate(QObject *parent)
    : QStyledItemDelegate(parent)
{
}

QColor DummyItemDelegate::statusColor(const QString &status)
{
    if (status == QStringLiteral("故障"))
        return QColor(0xc0392b);
    if (status == QStringLiteral("充电中"))
        return QColor(0x27ae60);
    if (status == QStringLiteral("占用"))
        return QColor(0xd68910);
    if (status == QStringLiteral("离线"))
        return QColor(0x7f8c8d);
    return QColor(0x2980b9); // 空闲
}

void DummyItemDelegate::drawCellBackground(QPainter *painter,
                                           const QStyleOptionViewItem &option,
                                           const QModelIndex &index) const
{
    QStyleOptionViewItem opt(option);
    initStyleOption(&opt, index);
    const QWidget *w = option.widget;
    QStyle *style = w ? w->style() : QApplication::style();
    style->drawPrimitive(QStyle::PE_PanelItemViewItem, &opt, painter, w);
}

void DummyItemDelegate::paint(QPainter *painter,
                              const QStyleOptionViewItem &option,
                              const QModelIndex &index) const
{
    const int col = index.column();

    if (col == DummyTableModel::ColStatus) {
        drawCellBackground(painter, option, index);
        paintStatus(painter, option, index.data(Qt::DisplayRole).toString());
        return;
    }

    if (col == DummyTableModel::ColValue) {
        drawCellBackground(painter, option, index);
        paintValue(painter, option, index.data(Qt::DisplayRole).toString().toDouble());
        return;
    }

    QStyledItemDelegate::paint(painter, option, index);
}

void DummyItemDelegate::paintStatus(QPainter *painter,
                                    const QStyleOptionViewItem &option,
                                    const QString &status) const
{
    painter->save();
    painter->setRenderHint(QPainter::Antialiasing, true);

    const QColor bg = statusColor(status);
    QRect r = option.rect.adjusted(8, 6, -8, -6);
    if (r.width() > 88)
        r.setWidth(88);

    painter->setPen(Qt::NoPen);
    painter->setBrush(bg);
    painter->drawRoundedRect(r, 8, 8);

    painter->setPen(Qt::white);
    painter->drawText(r, Qt::AlignCenter, status);
    painter->restore();
}

void DummyItemDelegate::paintValue(QPainter *painter,
                                   const QStyleOptionViewItem &option,
                                   double value) const
{
    painter->save();

    QRect bar = option.rect.adjusted(8, 8, -8, -8);
    const int fillW = qBound(0, int(bar.width() * value / 500.0), bar.width());

    painter->setPen(Qt::NoPen);
    painter->setBrush(QColor(0x334155));
    painter->drawRoundedRect(bar, 4, 4);
    painter->setBrush(QColor(0x38bdf8));
    painter->drawRoundedRect(QRect(bar.left(), bar.top(), fillW, bar.height()), 4, 4);

    painter->setPen(Qt::white);
    painter->drawText(bar, Qt::AlignCenter, QString::number(value, 'f', 2));
    painter->restore();
}

QSize DummyItemDelegate::sizeHint(const QStyleOptionViewItem &option,
                                  const QModelIndex &index) const
{
    QSize sz = QStyledItemDelegate::sizeHint(option, index);
    sz.setHeight(qMax(sz.height(), 32));
    return sz;
}

QWidget *DummyItemDelegate::createEditor(QWidget *parent,
                                         const QStyleOptionViewItem &option,
                                         const QModelIndex &index) const
{
    if (index.column() != DummyTableModel::ColStatus)
        return QStyledItemDelegate::createEditor(parent, option, index);

    QComboBox *box = new QComboBox(parent);
    box->addItem(QStringLiteral("空闲"));
    box->addItem(QStringLiteral("充电中"));
    box->addItem(QStringLiteral("占用"));
    box->addItem(QStringLiteral("故障"));
    box->addItem(QStringLiteral("离线"));
    return box;
}

void DummyItemDelegate::setEditorData(QWidget *editor, const QModelIndex &index) const
{
    QComboBox *box = qobject_cast<QComboBox *>(editor);
    if (!box) {
        QStyledItemDelegate::setEditorData(editor, index);
        return;
    }
    const int i = box->findText(index.data(Qt::EditRole).toString());
    if (i >= 0)
        box->setCurrentIndex(i);
}

void DummyItemDelegate::setModelData(QWidget *editor,
                                     QAbstractItemModel *model,
                                     const QModelIndex &index) const
{
    QComboBox *box = qobject_cast<QComboBox *>(editor);
    if (!box) {
        QStyledItemDelegate::setModelData(editor, model, index);
        return;
    }
    model->setData(index, box->currentText(), Qt::EditRole);
}
